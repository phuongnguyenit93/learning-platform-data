# Distinguishing Compile Errors from Architectural Verification Errors

> **Chapter:** Build Verification  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — building skills to verify Spring Modulith application boundaries using `ApplicationModules` and inter-module dependency rules, alongside `@ApplicationModuleTest`, event, database, and integration testing, and CI quality gates.

## 1. Common Problem

A pull request in a retail application adds a call from the `orders` module to `inventory.internal.StockJpaRepository`. The code **compiles successfully**, yet the architectural test job fails. A developer might mistakenly think “the compiler has a bug” or assume they can delete the test to fix the build.

In reality, the two verification layers answer **two different questions**:

- **Compile:** Is the Java code valid according to the language's syntax, types, and access rules?
- **Architectural verification:** Even when code is valid Java, do the application's modules comply with defined boundaries and dependency policies?

Outcomes to achieve after this lesson:

1. Distinguish application compilation errors, test compilation errors, and errors reported by `ApplicationModules.verify()`.
2. Explain why Java allowing access to a `public` type does not mean that type is a public API of an application module.
3. Construct two contrasting cases: **compile FAIL** and **compile PASS yet architectural verification FAIL**.
4. Identify errors via their location in build logs, JUnit reports, and exit codes; fix the root cause properly.
5. Integrate both verification layers into Maven/Gradle and CI without creating a “false green” state by skipping tests.

## 2. Mental Model: What Does the Compiler Check vs. What Does Spring Modulith Check?

| Criterion | Compile Error | Architectural Verification Error |
| --- | --- | --- |
| Detecting component | Java compiler (`javac`) invoked by Maven/Gradle | Spring Modulith `ApplicationModules.verify()`, typically invoked in a JUnit test |
| Question checked | Syntax, class names, types, method signatures, Java visibility, dependencies on compile classpath? | Are there module cycles, access outside published APIs, or `allowedDependencies` violations? |
| Example | Calling a nonexistent method or importing a package-private type from another package | `orders` uses a `public` class in `inventory.internal` even though that package is not part of the module API |
| Detection prerequisite | Code must be compiled | Main and test code must compile, verification test must run, and module scope must be accurate |
| Typical symptom | `cannot find symbol`, `incompatible types`, `is not public` | JUnit test fails and reports offending dependency/module |
| How to fix | Fix syntax, types, visibility, or dependency configuration | Fix dependency direction, use module API, change design, or intentionally adjust architectural policy |
| CI | Build fails at compile/testCompile | Build typically fails at the test step running `verify()` |

A compiler can confirm **“class A can call class B”**, whereas Spring Modulith adds the constraint **“is the module owning A allowed to depend on this part of the module owning B?”**.

Additional distinction: `ApplicationModules.verify()` performs verification of **dependency structure from code**, yet is typically triggered during the **test phase of the build**. It is not a syntax-checking step of the Java compiler.

## 3. Illustrating Application Architecture

Suppose the Spring Boot application class is in `com.example.shop` and has two application modules `orders` and `inventory`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   └── package-info.java
└── inventory/
    ├── StockQuery.java
    └── internal/
        ├── InventoryService.java
        └── StockJpaRepository.java
```

With Spring Modulith's default module detection mechanism, each direct subpackage of the application package is a module. Typically:

- `com.example.shop.inventory.StockQuery` in the module's root package is what can be published for other modules to use.
- `com.example.shop.inventory.internal.StockJpaRepository` is an internal detail. If the class is declared `public`, Java may allow code outside the package to import it; **it can still be an architecturally invalid dependency**.
- Named interfaces and module detection configurations can alter the published API; therefore, consider the application's actual policy when interpreting errors.

```mermaid
flowchart LR
    O["orders.OrderService"] -->|"valid"| API["inventory.StockQuery — API"]
    API --> IMP["inventory.internal.InventoryService"]
    IMP --> DB["inventory.internal.StockJpaRepository"]
    O -. "Java may allow; Modulith may reject" .-> DB
```

## 4. Case A: Code Does Not Get Past the Compiler

### 4.1. Missing Method or Type Mismatch

Suppose `StockQuery` only publishes:

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

But a developer writes:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockQuery;

class OrderService {
    private final StockQuery stockQuery;

    OrderService(StockQuery stockQuery) {
        this.stockQuery = stockQuery;
    }

    boolean canOrder(String sku) {
        // Intentionally wrong: StockQuery does not have an available(String) method
        return stockQuery.available(sku);
    }
}
```

`javac` cannot find a method with a matching signature. A typical error message (illustrative only, depending on compiler/version) looks like:

```text
error: method available in interface StockQuery cannot be applied to given types;
  required: String,int
  found:    String
```

This is a **compile** error, even though the code only interacts with a valid module API. The fix is to pass the `quantity` argument or properly align the Java contract. **There is no basis to conclude** that module architecture was violated.

### 4.2. Java Visibility Blocks Access

Suppose the type in `inventory.internal` **does not have** the `public` modifier:

```java
package com.example.shop.inventory.internal;

class StockJpaRepository {
    // package-private, only accessible from the same package
}
```

A class in `orders` tries to import that type:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockJpaRepository;
```

The compiler rejects the access because `StockJpaRepository` is not public in that package. This is a Java visibility error, before Spring Modulith rules even come into play.

**Very common point of confusion:** The same bad intent — “`orders` accesses `inventory` internals” — produces different outcomes depending on **Java** access rules. If the target type is not public, the compiler stops the build first; if the target type is public, compilation can PASS and the architectural error only surfaces when `verify()` is called.

## 5. Case B: Compile PASSES Yet Architectural Verification FAILS

Suppose `inventory.internal` has a `public` type:

```java
package com.example.shop.inventory.internal;

public final class InventoryDebugCounter {

    private InventoryDebugCounter() {
    }

    public static int currentCount() {
        return 42;
    }
}
```

Code in `orders`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.InventoryDebugCounter;

class OrderService {

    boolean hasAnyStock() {
        return InventoryDebugCounter.currentCount() > 0;
    }
}
```

The two files above **are valid under standard Java access rules**, provided both are in the compiled source set/classpath. Yet `orders` has coupled itself to the `inventory.internal` implementation package, which is not the default published API of the `inventory` module.

To catch that violation, write a JUnit Jupiter test in `src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When `verify()` analyzes modules under default policy and discovers `orders` depending directly on `inventory` internals, it reports a violation. JUnit marks the test as FAILED; Maven/Gradle can fail the build even though **earlier compilation PASSED**.

```mermaid
flowchart TD
    SRC["Source code contains inventory.internal import"] --> CMP{"javac"}
    CMP -->|"Java visibility valid"| CC["Compile PASS"]
    CC --> TEST["JUnit calls ApplicationModules.verify()"]
    TEST --> ARCH{"Valid module boundary?"}
    ARCH -->|"No"| FAIL["Architectural test FAIL"]
    ARCH -->|"Yes"| PASS["Architectural test PASS"]
    CMP -->|"Wrong type or inaccessible"| ERR["Compile FAIL: does not reach tests"]
```

To fix properly:

1. Identify the business need of `orders`, such as checking whether enough stock exists for a product.
2. Publish the `StockQuery` contract in the `inventory` root package.
3. Have a class in `inventory.internal` implement the contract.
4. Switch `orders` to use `StockQuery`, removing all references to `InventoryDebugCounter`.
5. Re-run the architectural test alongside related behavioral tests.

Example caller after fixing:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockQuery;

class OrderService {
    private final StockQuery stockQuery;

    OrderService(StockQuery stockQuery) {
        this.stockQuery = stockQuery;
    }

    boolean canOrder(String sku, int quantity) {
        return stockQuery.available(sku, quantity);
    }
}
```

Do not resolve the error by moving `StockJpaRepository` or `InventoryDebugCounter` to the root package just to make `verify()` PASS: doing so can turn an implementation detail into an API that is hard to change later.

## 6. Other Architectural Errors the Compiler Does Not Automatically Catch

### 6.1. Module Dependency Cycles

For example, a class in `orders` calls the API of `payments`, while a class in `payments` calls the API of `orders`:

```mermaid
flowchart LR
    O["orders"] --> P["payments"]
    P --> O
```

As long as calls are valid per Java and classpath rules, the compiler can still compile them. However, Spring Modulith checks for cycles **between application modules**. When the acyclic rule is violated, `verify()` makes the architectural test FAIL.

Remediation approaches include adjusting dependency direction so it becomes one-way, moving orchestration responsibility to an appropriate module, or using domain events when business requirements allow decoupled calls. When using events, you must separately test publishing, handling, and runtime failure scenarios.

### 6.2. Accessing a Public API Yet Violating `allowedDependencies`

Suppose `orders` is allowed to depend only on `inventory`, declared in `com.example.shop.orders.package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory")
package com.example.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

An import from `orders` to the **public API** of `payments` can still compile completely normally. Yet if `payments` is not in the allowed dependency list, `verify()` can report a policy violation.

This is an important distinction: **simply importing a type from another module's root package is not automatically valid**. Both the target module's API visibility and the source module's declared rules must be satisfied.

### 6.3. Named Interfaces and Rule Scope

A subpackage can be intentionally exposed via `@NamedInterface`. When configured, Spring Modulith can treat types exposed in the named interface as API rather than internals. The `allowedDependencies` policy can also reference named interfaces using the syntax `module::interface`.

Therefore, whether a given import path is valid depends on how the project declares module interfaces. Do not infer solely from the string `internal` in a package name; examine module structure **and** the actual policy recognized by `ApplicationModules`.

## 7. Distinguishing Application Code Errors from Test Code Errors

In Maven and Gradle, there is more than one compilation step:

| Phase | Maven/Gradle Example | When an Error Occurs |
| --- | --- | --- |
| Main code compilation | Maven `compile` / Gradle `compileJava` | Type or syntax errors in `src/main/java`; tests cannot execute yet |
| Test code compilation | Maven `test-compile` / Gradle `compileTestJava` | JUnit import errors, missing test dependencies, or Java errors in `src/test/java` |
| Test execution | Maven Surefire `test` / Gradle `test` | JUnit runs `ModuleArchitectureTest`; `verify()` detects violation and reports FAIL |
| Optional integration testing | Maven Failsafe / Gradle integration test task | DB, Spring context, HTTP, messaging, or other systems cause runtime errors |

Examples:

- `ModuleArchitectureTest.java` mistakenly imports a nonexistent package: **test compilation FAIL**, does not prove an architectural error.
- `ModuleArchitectureTest` compiles yet `ApplicationModules.verify()` reports `orders → inventory.internal`: **architectural verification FAIL**.
- `@ApplicationModuleTest` fails to start the Spring context due to a missing bean: **module/integration test FAIL**, insufficient on its own to conclude a static violation.
- Command runs zero tests: **no evidence** that architecture is valid, even if the build displays success.

When multiple errors coexist, **earlier errors can mask errors in later stages**. After fixing a compile error, re-run tests to determine whether an architectural error still remains.

## 8. Running a Controlled Experiment with Maven and Gradle

To see the difference clearly, use a Spring Boot project with Spring Modulith, JUnit Jupiter, and the proper root package declared. Create `ModuleArchitectureTest` as in section 5.

### 8.1. JUnit Support Configuration

Maven example when Spring Boot and Spring Modulith already have compatible dependency management/BOM:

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

Gradle Groovy DSL example in a project managing dependency versions:

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

Maven requires Surefire support for JUnit Platform; Gradle requires `useJUnitPlatform()`; test runtime requires the Jupiter TestEngine. If a suitable BOM/dependency management is missing, add compatible Spring Boot and Spring Modulith versions for your project.

### 8.2. Scenario 1 — Genuine Compile Error

Introduce the wrong-signature call `stockQuery.available(sku)` from section 4.1 into application code. Run:

```bash
# Maven: compile main source only
./mvnw compile

# Or Gradle: compile main Java source only
./gradlew compileJava
```

**Expected:** The command FAILS right in the compilation step; logs mention method signature or data types. Do not draw conclusions from `verify()` since the architectural test has not run.

### 8.3. Scenario 2 — Compile PASSES, Architectural Test FAILS

Fix the signature error so the compiler PASSES. Next, add a dependency from `orders` to a `public` type inside `inventory.internal` as in section 5.

```bash
# Maven: main code may compile successfully
./mvnw compile

# Then run the architectural test
./mvnw -Dtest=ModuleArchitectureTest test
```

Or Gradle:

```bash
./gradlew compileJava
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
```

**Expected:** `compile`/`compileJava` PASSES; the JUnit test FAILS due to boundary-crossing dependency. This is an **architectural verification error**, not a Java compiler error.

### 8.4. Scenario 3 — Fix the Design and Re-verify

Remove the direct dependency on `inventory.internal`, switch `orders` to use `inventory.StockQuery`, and ensure behavioral tests still reflect business logic accurately. Run:

```bash
# Maven: run build through verify phase (including Surefire tests)
./mvnw -B verify

# Or Gradle: run Java plugin verification lifecycle
./gradlew check
```

**Expected:** The architectural test PASSES. Running the full test suite helps catch behavioral issues if updating the dependency affected application logic.

Note: `mvn verify` is a **Maven lifecycle phase**, different from `ApplicationModules.verify()`. Gradle `check` also does not invoke Spring Modulith automatically; it only runs the architectural test if the `test` task or a corresponding task is actually configured and executed.

## 9. Reading Logs to Identify the Error Layer

When a build fails, do not just read the last line `BUILD FAILURE` or `BUILD FAILED`. Find the first stage reporting an error and cross-reference the following table:

| Log Clue | What to Suspect? | Check Next |
| --- | --- | --- |
| `maven-compiler-plugin:compile`, `Task :compileJava FAILED` | Main Java code failed to compile | `src/main/java` path, line number, `javac` message |
| `maven-compiler-plugin:testCompile`, `Task :compileTestJava FAILED` | Test source failed to compile | `org.junit.jupiter.api.Test` import, test dependencies, bad API usage in tests |
| `maven-surefire-plugin:test`, `Task :test FAILED` | One or more tests did not pass | Test class, exception, JUnit reports; not automatically an architectural error |
| `ModuleArchitectureTest.respectsModuleBoundaries()` FAILS naming an invalid module relation | `verify()` detected an architectural violation | Source module, target module, public API, `allowedDependencies`, cycles |
| `@ApplicationModuleTest` fails due to context/bean | Module initialization or runtime test behavior error | Bean configuration, test bootstrap, dependencies outside module scope |
| Tests using DB or message broker fail | Integration failure | Connections, data, transactions, events/consumers |
| Command finishes successfully with 0 tests | Test not discovered or filtered/skipped | Class name, test engine, filters, source set, and reports |

Illustrative log examples of the two failure paths:

```text
# A. Compile error: tests have not run
Task :compileJava FAILED
error: method available(...) cannot be applied to given types
BUILD FAILED

# B. Compile succeeded, architectural test failed
> Task :compileJava
> Task :test FAILED
ModuleArchitectureTest > respectsModuleBoundaries() FAILED
  [violation: orders references inventory.internal]
BUILD FAILED
```

These are condensed messages for learning how to read logs, **not verbatim Spring Modulith exceptions**. Error types and phrasing vary across library, Gradle, or Maven versions.

### Where to Find Reports?

- **Maven Surefire:** usually in `target/surefire-reports/`, containing XML and text files per test class name.
- **Gradle test:** usually in `build/test-results/test/` (XML) and `build/reports/tests/test/index.html` (HTML).

If logs only say `ModuleArchitectureTest` FAILED, open the report and inspect the dependency-related **cause**. If the report contains test initialization errors or `NoClassDefFoundError`, reclassify it: that may be a classpath/configuration failure rather than proof of an architectural rule violation.

## 10. Decision Table: What to Fix First?

| Situation | First Action | What to Verify Afterward |
| --- | --- | --- |
| `cannot find symbol`, wrong method signature | Fix name, type, or signature in Java code | `compile` PASSES; re-run architectural test |
| Importing a package-private class from another package | Check Java visibility and API design | If business requires cross-module communication, use an appropriate API instead of arbitrarily making it `public` |
| Compile PASSES, test cites `orders → inventory.internal` | Remove internal dependency; use a module contract | `verify()` PASSES and business tests remain accurate |
| Compile PASSES, test cites cycle `orders ↔ payments` | Fix dependency direction or reassign responsibilities | Cycle is gone; test related business flows |
| Compile PASSES, test cites `allowedDependencies` | Compare policy against actual need | Only change policy when it is an intentional architectural decision |
| Test terminates before `verify()` is invoked | Fix test bootstrap/configuration error | Test genuinely calls `verify()` with clear outcome |
| Maven/Gradle PASSES yet test is absent | Fix test discovery, skip/filter/task selection | Reports show test executed; test a negative violation |

Rule of practice: **identify the exact error layer before fixing**. Automatically raising visibility to `public`, exposing repositories in the public API, or disabling the test can turn one step green while undermining module independence.

## 11. Putting Both Error Types into the CI Quality Gate

A CI pipeline must protect both Java code validity and module architecture validity:

```mermaid
flowchart TD
    PR["Pull request"] --> CP["Compile application and test code"]
    CP -->|"FAIL"| STOP1["CI FAIL: fix compile error"]
    CP -->|"PASS"| AT["JUnit calls ApplicationModules.verify()"]
    AT -->|"FAIL"| STOP2["CI FAIL: fix architectural violation"]
    AT -->|"PASS"| RT["Unit / module / event / DB / integration tests"]
    RT -->|"FAIL"| STOP3["CI FAIL: fix behavioral or integration error"]
    RT -->|"PASS"| DONE["Required checks succeeded"]
```

GitHub Actions example for a Maven Wrapper project; adjust Java version to your project:

```yaml
name: Build and architecture verification

on:
  pull_request:
  push:
    branches: [main]

jobs:
  build-and-verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Compile and run JUnit verification
        run: ./mvnw -B verify
      - name: Upload test reports for diagnosis
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: target/surefire-reports/
          if-no-files-found: warn
```

For a Gradle Java project using Gradle Wrapper and JUnit Platform, the equivalent build step is:

```yaml
- name: Compile and run JUnit verification
  run: ./gradlew --no-daemon check
```

These commands assume the project has a test task/plugin executing `ModuleArchitectureTest` and does not ignore failures. To **block merging**, repository administrators must configure the verification job as a *required status check* on the protected branch. An existing workflow without a required job does not yet form a reliable merge gate.

### Causes of “False Green” CI Runs

- Maven runs `-DskipTests` or `-Dmaven.test.skip=true`; Gradle runs `-x test`.
- Test class does not match discovery conventions; test engine is missing or Gradle lacks `useJUnitPlatform()`.
- Settings like `continue-on-error: true`, `testFailureIgnore`, `ignoreFailures`, or scripts swallowing exit codes prevent the job from reflecting failures.
- Running only a subproject without the architectural test; a custom test task not wired into `check`.
- `ApplicationModules.of(...)` selects too narrow a root package, omitting modules.
- CI filters tests by tag and accidentally excludes the architectural test, or executes **0 tests** yet still reports success.

**How to prove the gate:** intentionally add a dependency from `orders` to a `public` type in `inventory.internal` on a test branch; confirm compile alone PASSES, architectural test FAILS, CI job FAILS, and required check does not pass. After fixing with the module API, confirm tests and job PASS. There is no need to merge broken code to perform this check.

## 12. Architectural Verification Does Not Replace Runtime Testing

`ApplicationModules.verify()` protects architectural dependency relationships recognized by the tool. It does **not** tell you whether events are published at the right time, Spring beans initialize properly, database transactions roll back, or HTTP endpoints return the right data.

| Check | Specific Question |
| --- | --- |
| Java compiler | Is source code valid in syntax, types, and access rules? |
| `ApplicationModules.verify()` | Are boundaries and dependency rules between application modules valid? |
| Unit test | Is business logic correct for input cases and error branches? |
| `@ApplicationModuleTest` | Does the module run properly within its Spring test context? |
| Event test | Are events published and processed properly by listeners in success/failure scenarios? |
| Database integration test | Do repositories, transactions, schemas/migrations, and data behave properly? |
| Integration/end-to-end test | Do components and systems communicating over HTTP, DB, and brokers collaborate properly? |

In addition, dependencies expressed only indirectly via reflection, string class names, HTTP calls, or message brokers may fall outside static code inference. Thus, a passing build after `verify()` means **the configured and analyzed architectural rules passed**, not proof that the entire system cannot have bugs.

## 13. Hands-On Exercise: Reproducing and Classifying Three Build States

**Context:** Application `ShopApplication` has `orders`, `inventory`, and `ModuleArchitectureTest` as above. Pick **one** real build tool for the project; there is no need to maintain both Maven and Gradle simultaneously.

### Task A — Produce a Compile Error

1. Keep `StockQuery.available(String, int)`, but in `orders` intentionally call `available(sku)`.
2. Run `./mvnw compile` or `./gradlew compileJava`.
3. Record the file path, line number, and compiler message.
4. Fix the call signature and confirm compile PASSES.

**Evidence to collect:** the error comes from the compiler, **not** a violation report from `ApplicationModules.verify()`.

### Task B — Produce an Architectural Verification Error

1. Declare a `public` type in `inventory.internal`.
2. Reference that type from a class in `orders`.
3. Run `compile`/`compileJava`; confirm PASS.
4. Run `ModuleArchitectureTest`; confirm FAIL with a boundary violation.
5. Switch `orders` to use the `StockQuery` API, re-run the test; confirm PASS.

**Evidence to collect:** the exact same code compiled yet failed the architectural test; a design fix resolves the violation without disabling the test.

### Task C — Verify the Build Gate

1. Run the full build command `./mvnw -B verify` or `./gradlew check`.
2. Check reports for `ModuleArchitectureTest` and other required tests.
3. On a test branch, reproduce the violation while keeping the compiler PASSING; confirm the CI job FAILS.
4. Fix the architecture; verify related unit tests, `@ApplicationModuleTest`, event/database/integration tests; confirm the job PASSES.
5. Confirm that job is a required check before merging.

### Completion Criteria

- [ ] Can distinguish `compile`, `testCompile`, and JUnit test failure logs.
- [ ] Have an example of compile FAIL due to Java type/signature, without misattributing it as an architectural error.
- [ ] Have an example of compile PASS yet `ApplicationModules.verify()` FAIL.
- [ ] Have a fix using a valid module API and verified PASS result.
- [ ] Confirmed `ModuleArchitectureTest` actually executes in Maven/Gradle and CI.
- [ ] Neither compiler, architectural test, nor runtime test errors are skipped or swallowed.
- [ ] CI distinguishes compile errors from architectural test errors via reports/logs and blocks merges on errors.

## 14. Self-Assessment Questions

1. Why is `public` in Java not synonymous with an API allowed by Spring Modulith?
2. If `StockJpaRepository` is package-private and `orders` imports it directly, which error typically occurs first?
3. When `./mvnw compile` PASSES yet `./mvnw test` FAILS, how do you know whether it is a `verify()` violation or a runtime failure in another test?
4. Why does failing test compilation due to a wrong `org.junit.jupiter.api.Test` import not prove module architecture was violated?
5. Can the compiler detect dependency cycles **between application modules** or `allowedDependencies` violations? Why or why not?
6. What does a successful build with no `ModuleArchitectureTest` in the report allow you to conclude about architecture?
7. After fixing a dependency from `orders` to `inventory`, why must you still run `@ApplicationModuleTest` and related behavioral tests?

**Takeaway:** Compilation checks **whether Java code is valid**; `ApplicationModules.verify()` checks **whether dependencies between application modules follow architectural rules**. Compile errors can block tests before they run. Conversely, completely valid compiled code can still violate module boundaries; when JUnit runs `verify()` in Maven/Gradle, those errors must fail the CI gate.
