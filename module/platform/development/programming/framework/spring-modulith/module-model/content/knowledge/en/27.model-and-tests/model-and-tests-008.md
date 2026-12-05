# Integrating `verify()` into the Test Suite

Architectural rules in a modular monolith are only valuable when verified regularly. If a team discovers cyclic dependencies or internal package accesses only during manual review, the flaw may already have spread across multiple modules. Spring Modulith provides `ApplicationModules.verify()` to turn module boundary checks into an automated test in your test suite.

You simply build the model from the application class and call `verify()` inside a JUnit test. This test can run alongside existing unit and integration tests and serve as an architectural gate in your build and CI pipeline.

## 1. Why put `verify()` into the test suite?

When multiple teams develop a Spring Boot application together, a small change can introduce unintended dependencies. For instance, the `shipping` module imports an internal repository from `inventory` because that class happened to be available and declared `public`. The code compiles, yet the module design has been broken.

`ApplicationModules.verify()` analyzes module structure and checks the architectural rules Spring Modulith recognizes, including:

- Cyclic dependencies between application modules.
- Accessing another module's internal packages instead of its public API or named interfaces.
- Dependencies outside `allowedDependencies` when a module declares that restriction.
- Additional verification rules configured in the project, if any.

Placing `verify()` inside a test ensures every change is checked against the same standard. When a violation occurs, the test fails and reports the dependency relationships that need attention.

## 2. Creating an architecture test

Suppose the main Spring Boot class sits in the root package `com.example`:

```text
src
├── main
│   └── java
│       └── com/example
│           ├── Application.java
│           ├── inventory
│           └── shipping
└── test
    └── java
        └── com/example
            └── ModularityTests.java
```

Create `ModularityTests.java` in the test source set:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`ApplicationModules.of(Application.class)` uses the application class as the starting point to discover modules in that package hierarchy. `verify()` executes architectural checks on that model. If a violation is found, the method throws a verification error and JUnit marks the test as failed.

This is a regular JUnit test. It requires no `@SpringBootTest`, no `ApplicationContext` startup, no database connection, and no server execution. Verification relies on the package model and application types, so it runs fast as part of the test suite.

## 3. Ensuring the build tool discovers the test

Place the test in `src/test/java` and name it according to the convention your project's test configuration expects, such as `ModularityTests`. For JUnit Jupiter, make sure JUnit is on the test classpath and the test engine is configured in the build.

The artifact containing `ApplicationModules` (typically `spring-modulith-core`, directly or transitively) must also be on the test classpath. Use a Spring Modulith version aligned with the application's other Spring Modulith dependencies.

When tests are configured properly, the architecture test runs with the normal test command:

```bash
# Maven Wrapper
./mvnw test

# Gradle Wrapper
./gradlew test
```

There is no need to create a separate manual architecture check step in CI if the pipeline already runs the full test task. What needs to be confirmed is that the pipeline does not exclude `ModularityTests` via include/exclude patterns or custom test configurations.

## 4. Keeping one clear architectural checkpoint

Typically, one dedicated test class is enough to verify the application's entire module model:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    private final ApplicationModules modules =
            ApplicationModules.of(Application.class);

    @Test
    void moduleDependenciesAreValid() {
        modules.verify();
    }
}
```

Keeping this test focused on architecture makes its role obvious to readers and avoids repeating the same verification across multiple test classes. If an application has multiple entry points or multiple independent module models, you can create separate tests for each model and specify the corresponding root class.

Do not place `verify()` inside individual business unit tests. Unit tests should verify the behavior of one component; architecture tests verify cross-module relationships across the whole application. Separating responsibilities this way keeps the test suite maintainable and avoids redundant verification overhead.

## 5. Reading and handling test failures

For example, the `shipping` module directly depends on an internal implementation in `inventory`:

```java
package com.example.shipping;

import com.example.inventory.internal.InventoryService;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final InventoryService inventory;

    ShippingService(InventoryService inventory) {
        this.inventory = inventory;
    }
}
```

If `InventoryService` resides in an unexposed internal package, `ApplicationModules.verify()` reports a violation when analyzing dependencies. The fix is for `inventory` to expose a suitable contract—such as `InventoryOperations` in the root package or in a named interface `inventory::api`—and then inject that contract into `ShippingService`.

When the test fails, follow this sequence:

1. Read the violation list to identify the source module, target module, and offending type/package.
2. Determine whether the dependency reflects a legitimate business need or an accidental access to internal details.
3. If the need is valid, add or adjust a public API in the owning module; if the dependency is unnecessary, remove it.
4. If the module specifies `allowedDependencies`, update the rule only when the relationship is architecturally permitted and clearly justified.
5. Re-run the architecture test and related business tests.

Do not disable the test or relax all rules simply to make the build green. Every exception weakens module boundary protection and should be weighed as an architectural decision.

## 6. Combining `verify()` with other test types

`verify()` and module integration tests serve different purposes:

| Test type | Purpose | Requires starting a Spring context? |
|---|---|---|
| Architecture test with `ApplicationModules.verify()` | Verify package structure, APIs, and cross-module dependency relationships | No |
| Unit test | Verify behavior of a class or small unit | Usually no |
| Module integration test, e.g., using `@ApplicationModuleTest` | Verify how beans and components within a module collaborate | Yes, per test configuration |
| End-to-end test | Verify business flows across multiple application components | Usually yes |

A module may have its own unit tests and module integration tests. An architecture test should still run at the application level to catch cross-module dependencies, even when each individual module has thorough behavioral tests.

## 7. Using `VerificationOptions` when extra rules are needed

If the project defines additional ArchUnit rules or needs to customize the verification set, you can pass `VerificationOptions` to `verify()`:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ArchitectureTests {

    @Test
    void verifiesModulesWithProjectRules() {
        var options = VerificationOptions.defaults();

        ApplicationModules.of(Application.class).verify(options);
    }
}
```

This example uses default options to illustrate the extension point. Once you have custom rules, construct shared options in a test helper class and attach those rules intentionally. Use `andAdditionalVerifications(…)` if you want to keep default additional verifications; `withAdditionalVerifications(…)` replaces the default additional verification group with the supplied one.

If the project has no extra rules, a simple `verify()` call suffices. Only add configuration when it protects a genuinely needed architectural convention.

## 8. Integrating the architecture test into CI

A CI pipeline should run the test suite on every change that could affect module structure. When `ModularityTests` is a standard JUnit test, it runs along with the test task the pipeline already executes.

Example verification flow:

```text
Developer creates commit or pull request
                |
                v
       Build and compile tests
                |
                v
       Run entire test suite
                |
                v
       ModularityTests.verify()
                |
          +-----+-----+
          |           |
        Valid     Violations
          |           |
          v           v
      CI continues   Test fails,
      next steps     review dependencies
```

To ensure the test genuinely protects the architecture, verify that:

- The test class is discovered by the build tool and not excluded from CI.
- The pipeline runs the test task, not merely compilation or artifact packaging.
- Failures from the architecture test fail the job just like any other test.
- When changing module packages or APIs, the pull request updates both source code and related architectural decisions.

## 9. Practice exercise

1. Create `ModularityTests` in `src/test/java` under the same root package as the `Application` class.
2. Call `ApplicationModules.of(Application.class).verify()` inside a `@Test` method.
3. Run the test suite with the project's build tool and confirm the architecture test appears in the results.
4. Temporarily introduce a dependency from one module to an internal package of another module and observe the test fail.
5. Move the dependency to an exposed root package or named interface, then re-run the test.
6. Confirm CI executes the test task and treats architectural violations as build failures.

After completing the exercise, you should be able to explain why `verify()` belongs in an application-level architecture test, how it differs from module integration tests, and how it prevents invalid dependencies from creeping back in future changes.

## References

- [Verifying Application Module Structure – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Application Module Tests – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/testing.html)
- [VerificationOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
