# Keeping the Model in Tests for Repeated Checks

When testing a modular monolith architecture, you often need to make multiple assertions against the same module structure: confirming there are no dependency cycles, checking whether a module exists, inspecting the module list, or checking a specific architectural rule. If every test method recreates the model with `ApplicationModules.of(ShopApplication.class)`, the tests repeat the same codebase analysis step.

You can create the model once within the test scope and hold it in a shared field. Related tests read the same `ApplicationModules` object, making the checks more consistent and avoiding unnecessary repeated module discovery.

This lesson focuses on retaining the model in tests, choosing the sharing scope, and organizing repeated checks. The goal is to have business boundaries, public APIs, and inter-package dependencies verified automatically every time the test suite runs.

## 1. Why Keep the Model?

`ApplicationModules.of(...)` analyzes packages and architectural metadata to build the module model in memory. This is the preparation step for operations such as iterating over modules, looking up modules, and calling `verify()`.

Suppose a sales application has three modules: `catalog`, `orders`, and `customers`. The team wants to check several things:

- All modules comply with architectural rules.
- The `orders` module is recognized in the model.
- The model is iterable for other checks or reports.
- Other architectural checks in the same test suite share a single starting point.

If every test method calls `ApplicationModules.of(ShopApplication.class)`, the team repeats the model creation step:

~~~java
@Test
void verifiesArchitecture() {
    ApplicationModules.of(ShopApplication.class).verify();
}

@Test
void containsOrdersModule() {
    ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

    assertTrue(modules.getModuleByName("orders").isPresent());
}
~~~

The approach above is conceptually valid, but each test decides its own starting point and creates its own model. When there are many checks, repeated initialization makes the code longer and can increase execution time.

Instead, create the model once and keep it in a field:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    private static final ApplicationModules MODULES =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesArchitecture() {
        MODULES.verify();
    }

    @Test
    void containsOrdersModule() {
        assertTrue(MODULES.getModuleByName("orders").isPresent());
    }
}
~~~

The `static final` field is initialized once when the test class is loaded. The test methods in the class share that object. Each test still performs an independent check, while model preparation is centralized in one place.

## 2. Keeping the Model in a Single Test Class

This is the simplest approach when architectural checks live in the same JUnit 5 class.

~~~java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    private static final ApplicationModules MODULES =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesModuleStructure() {
        MODULES.verify();
    }

    @Test
    void containsOrdersModule() {
        assertTrue(MODULES.getModuleByName("orders").isPresent());
    }

    @Test
    void containsCatalogModule() {
        assertTrue(MODULES.getModuleByName("catalog").isPresent());
    }
}
~~~

In this example:

1. `ApplicationModules.of(ShopApplication.class)` creates the model based on the application class.
2. The `MODULES` field holds the reference to the model throughout the lifecycle of the test class.
3. The `verifiesModuleStructure()` test calls `verify()` to check architectural rules.
4. Other tests look up modules from the same model.

Each test method expresses only what it wants to assert. Choosing the application class and creating the model are declared in one central place, so when the application entry point changes, the team only needs to update one location.

With JUnit 5, you can also place the setup in `@BeforeAll`:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    private static ApplicationModules modules;

    @BeforeAll
    static void createModuleModel() {
        modules = ApplicationModules.of(ShopApplication.class);
    }

    @Test
    void verifiesModuleStructure() {
        modules.verify();
    }

    @Test
    void containsOrdersModule() {
        assertTrue(modules.getModuleByName("orders").isPresent());
    }
}
~~~

`@BeforeAll` runs once before the tests in the class. This method must be `static` by default in JUnit Jupiter. If using `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, JUnit allows `@BeforeAll` to be an instance method; however, a `static final` field is usually more concise when the model does not need to change.

Do not both create a model in `@BeforeAll` and create another model inside individual tests. Choose one clear initialization approach so all checks in the class share the exact same starting point.

## 3. Sharing the Model Across Multiple Test Classes

As the test suite grows, the team may split checks by purpose: one class checking overall structure, one class checking the module list, and one class checking specific rules. If each class calls `ApplicationModules.of(...)` on its own, the setup remains duplicated.

You can place the model in a package-private helper class in the test directory:

~~~java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;

final class ModulithTestModel {

    static final ApplicationModules MODULES =
        ApplicationModules.of(ShopApplication.class);

    private ModulithTestModel() {
    }
}
~~~

Then the test classes share the `MODULES` field:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;

class ModuleArchitectureTests {

    @Test
    void verifiesAllModuleRules() {
        ModulithTestModel.MODULES.verify();
    }
}
~~~

~~~java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ModuleInventoryTests {

    @Test
    void ordersModuleIsPresent() {
        assertTrue(
            ModulithTestModel.MODULES
                .getModuleByName("orders")
                .isPresent()
        );
    }

    @Test
    void catalogModuleIsPresent() {
        assertTrue(
            ModulithTestModel.MODULES
                .getModuleByName("catalog")
                .isPresent()
        );
    }
}
~~~

Both test classes access the same model through `ModulithTestModel.MODULES`. The team can extend this helper class whenever a unified initialization point is needed for architectural checks.

The shared model should live in the test source set, such as `src/test/java`, because it is a testing utility. There is no need to put the helper class or model field in the application's production code.

Another option is creating a base class for architecture tests and declaring a `protected static final` field for subclasses to use. However, a helper class with a `static final` field usually expresses the sharing relationship more clearly and avoids creating an inheritance hierarchy just to share a single object.

## 4. Combining Multiple Checks on the Same Model

Once the model is retained, you can organize tests by individual concern without recreating the object.

For example, a test class can both verify all rules and check specific characteristics of the model:

~~~java
package com.acme.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    private static final ApplicationModules MODULES =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesModuleStructure() {
        MODULES.verify();
    }

    @Test
    void discoversExpectedModules() {
        assertTrue(MODULES.getModuleByName("catalog").isPresent());
        assertTrue(MODULES.getModuleByName("orders").isPresent());
        assertTrue(MODULES.getModuleByName("customers").isPresent());
    }

    @Test
    void exposesIterableModel() {
        assertTrue(MODULES.iterator().hasNext());
    }

    @Test
    void exposesStreamModel() {
        assertTrue(MODULES.stream().count() > 0);
    }
}
~~~

These tests illustrate four usages:

| Check | Question Answered |
|---|---|
| `verify()` | Does the module structure comply with architectural rules? |
| `getModuleByName()` | Was the expected module recognized? |
| `iterator()` | Can the modules in the model be iterated over? |
| `stream()` | Can the Stream API be used to inspect the module set? |

Module presence checks do not replace `verify()`. A module may be recognized yet still depend improperly on an internal package or participate in a dependency cycle. Therefore, keep the architectural verification test as part of the test suite.

Conversely, `verify()` does not replace every assertion about application intent. If the team requires the `orders` module to exist, a separate assertion on module presence expresses that requirement more directly.

## 5. Organizing Repeated Checks in CI

The value of keeping the model becomes clearest when architectural checks become a stable part of the build process.

An architecture test should run alongside other automated tests:

~~~text
Source code change
      |
      v
Run test suite
      |
      v
Create ApplicationModules model
      |
      +--> Check expected modules
      |
      +--> Check rules with verify()
      |
      v
Report results to CI
      |
      +--> PASS: continue pipeline
      |
      +--> FAIL: inspect violations and fix architecture
~~~

When a change introduces an invalid dependency, the `verify()` test will fail. The team can inspect the violation report to determine which module accessed an internal package or which dependency relationships formed a cycle.

Name tests after the architectural condition they protect, such as `verifiesModuleStructure` or `ordersModuleIsPresent`. Clear names help CI logs show which type of rule is being checked.

If a project has multiple test classes, you can group related tests into a package or an architecture test group. What matters is that all tests use the same application class as the starting point, so results across runs are comparable and explainable.

## 6. Lifecycle Scope of the Shared Model

A `static final` field does not mean the model persists forever. It is only retained for the lifetime of the loaded class within a given JVM and corresponding classloader.

A few points to keep in mind:

- Within a single test class, a `static final` field is initialized once when the class is loaded.
- If multiple test classes use a shared helper class, the helper class's static field is initialized when the helper class is loaded in that classloader.
- If the build runs tests in separate JVMs or forks, each process has its own lifecycle and copy of the model.
- When running a new test execution with a fresh classpath, the model is recreated from the codebase and environment of that run.

Therefore, keeping a shared model avoids repeated analysis within an appropriate scope, but does not create a persistent cache across builds.

The model also reflects the structure and metadata at the time it was created. If a test alters the classpath, module detection configuration, or input data so the analysis scope differs, do not continue using the old object to represent the new state. Create a new model in the test run that has the corresponding environment.

`ApplicationModules` is an in-memory architectural model, not a Spring `ApplicationContext`. Keeping the model in tests does not mean keeping a running Spring container and does not require booting the entire application to call module analysis APIs.

## 7. Common Mistakes When Reusing the Model

**Creating the model in multiple places without reason.** If tests check the same application with the same base package, share a single initialization point. Multiple independent static fields make it harder for the team to know which test uses which configuration.

**Using the wrong application class as the anchor.** `ApplicationModules.of(...)` analyzes the scope starting from the passed class or package. If a test uses a different application class, the model may describe a different scope. Agree on one bootstrap class representing the application to verify.

**Checking only that modules exist.** Successful lookup does not prove module boundaries are valid. Keep a test that calls `verify()` to check architectural rules.

**Putting test fixtures into production code.** The model is retained for testing purposes, so the helper class belongs in the test source set. Production code should not depend on JUnit fixture structures.

**Treating the model as always-up-to-date runtime state.** The object does not automatically rescan the codebase after creation. When you need to analyze a new state, create a new object in the appropriate run.

**Sharing mutable state across tests.** The shared model should be treated as read-only analysis data for inspection and verification. Avoid attaching per-test mutable state to the shared fixture, as that causes tests to interfere with one another.

## Conclusion

Keeping an `ApplicationModules` object in tests lets multiple architectural checks use the same model built from the same starting point. For a single test class, you can use a `static final` field or initialize it in `@BeforeAll`. When multiple test classes need to share it, place the model in a helper class in the test source set.

From the shared model, the team can check module presence, iterate through the module list, and call `verify()` to protect architectural boundaries. When these checks run regularly in CI, modular monolith rules are upheld across every change in the codebase rather than only being confirmed at design time.
