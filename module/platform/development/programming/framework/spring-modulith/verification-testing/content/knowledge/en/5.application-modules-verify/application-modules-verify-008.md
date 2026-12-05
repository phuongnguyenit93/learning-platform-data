# Does `ApplicationModules.verify()` Return a Value or Throw an Exception on Violations?

## 1. Direct Answer

**When a module architecture violation is detected, `ApplicationModules.verify()` throws an exception.** This is how verification signals failure. The method does not return a `boolean` (`true` or `false`) for developers to check in an `if` statement.

If no violations are detected, the call **completes normally**. If a violation is detected, execution is interrupted by an exception; when the call is inside a JUnit test and the exception is not swallowed, **JUnit marks the test as failed**. As a result, Maven/Gradle's test step and CI quality gates can block changes that violate architectural rules from being merged.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesFollowArchitectureRules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify(); // Normal => test passes; throws exception => test fails.
    }
}
```

There is no need to write `assertTrue(modules.verify())` or manually check `if (modules.verify())`. `verify()` is used with **assertion-like semantics for verifying an architectural condition**, similar to a test assertion.

This lesson belongs to the **ApplicationModules.verify** chapter in the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The goal is to properly understand architecture failure signals so they can be combined with `@ApplicationModuleTest`, event testing, database testing, integration testing, and required CI checks to prevent invalid dependencies and regressions.

## 2. What Is `verify()` Checking?

Suppose the application has three business modules:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── ProductJpaRepository.java
├── ordering
│   ├── OrderService.java
│   └── package-info.java
└── payment
    └── PaymentService.java
```

With default detection, direct subpackages under the application's root package are application modules. `ApplicationModules.of(ShopApplication.class)` builds a model of the discovered modules along with static dependency relationships between their types. `verify()` checks this model against architectural rules, typically including:

| Rule group | Example violation | Meaning |
| --- | --- | --- |
| No dependency cycles between modules | `ordering → payment → ordering` | Bidirectional dependencies blur responsibilities and increase coupling. |
| No access to internal APIs of other modules | `ordering.OrderService` references `catalog.internal.ProductJpaRepository` | Source module crosses the interface published by `catalog`. |
| Comply with declared dependency restrictions | `ordering` allows only `catalog` yet uses `payment.PaymentService` | Code moves in a disallowed dependency direction. |

Additional rules may apply when the project integrates other architecture verification tools or custom configurations. This lesson focuses on **how `verify()` communicates results**, applying to violations detected by the verifier.

Note: `verify()` checks **static dependency relationships**. It does not execute an order flow, send real events, or query database tables to conclude business correctness.

## 3. Two Result Branches: Normal Completion or Throwing an Exception

You can picture the execution flow as follows:

```mermaid
flowchart TD
    START["JUnit calls modules.verify()"] --> CHECK["Spring Modulith verifies architecture"]
    CHECK --> DECIDE{"Violations detected?"}
    DECIDE -->|"No"| RETURN["Call completes normally"]
    RETURN --> GREEN["JUnit test passes if no other errors occur"]
    DECIDE -->|"Yes"| THROW["Throws exception describing violations"]
    THROW --> RED["JUnit test fails if exception is not swallowed"]
    RED --> CI["Test / CI job fails"]
```

Three important points follow from this diagram:

1. **There is no return value meaning `false`.** There is no need to cast or store a `valid = ...` variable to check the outcome.
2. **The JUnit test needs no extra assertion** after `verify()`. If the call throws an exception, the test framework already treats it as a failure.
3. **If test code catches and ignores the exception**, JUnit will see the test finish normally and report a false pass, even though architectural errors were detected.

This understanding also applies when invoking `verify()` in a custom architecture checking tool: for the build process to know about violations, the exception must propagate out or be explicitly converted into a build error.

### Does `verify()` Return a Report Object?

Distinguish **completing a method** from **returning a result for conditional branching**. Spring Modulith's standard `verify()` API is used as a verification command: call it and observe **success or an exception**, not as an API returning a `boolean` or a list of errors to iterate over.

If you need to format violation reports in a custom structure, consult the violation-detection APIs and error-reporting mechanisms **appropriate for the Spring Modulith version your project uses**. Do not guess a return type from the name `verify()`. For standard quality gates, a direct call like the JUnit snippet above is sufficient.

### Which Exception Type Specifically?

The exception class name, how multiple violations are aggregated, and the message format can vary across library versions or integrated verification rules. What matters for an architecture test is that **an exception escapes on violation**. Do not write tests that depend on the error message containing a fixed sentence or having an exact single line of output.

## 4. Example 1: Internal Package Access Causes `verify()` to Fail

Suppose `catalog` publishes a contract in its root package:

```java
// com/example/shop/catalog/ProductCatalog.java
package com.example.shop.catalog;

public interface ProductCatalog {
    boolean existsById(Long id);
}
```

The repository is an internal implementation detail:

```java
// com/example/shop/catalog/internal/ProductJpaRepository.java
package com.example.shop.catalog.internal;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, Long> {
}
```

In the example, `ProductEntity` is defined in the same internal package. Suppose `ordering` uses that repository directly:

```java
// com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

import com.example.shop.catalog.internal.ProductJpaRepository;

public class OrderService {

    private final ProductJpaRepository products;

    public OrderService(ProductJpaRepository products) {
        this.products = products;
    }

    public boolean mayOrder(Long productId) {
        return products.existsById(productId);
    }
}
```

At the Java level, `ProductJpaRepository` can be referenced because the interface is declared `public`. However, at the **application module** level:

- Source type `ordering.OrderService` belongs to the `ordering` module.
- Target type `catalog.internal.ProductJpaRepository` belongs to a subpackage of the `catalog` module.
- That subpackage is not part of the published API under default configuration.
- A direct dependency from `ordering` to `catalog`'s internal detail violates module boundaries.

When running `modules.verify()` on the application, Spring Modulith detects the invalid static relationship and **throws an exception**; the standard JUnit test fails.

**Illustration of error report content** (not verbatim output or a format guarantee):

```text
Architecture verification failed
  Source module: ordering
  Source type:   ordering.OrderService
  Target module: catalog
  Target type:   catalog.internal.ProductJpaRepository
  Problem:       target type is not part of published module API
```

Useful information for fixing includes **source module/type, target module/type, and violated rule**. When reading actual output, rely on the details provided by your library version rather than comparing character-for-character against this example.

### Fixing the Boundary Properly

`ordering` should use the `catalog.ProductCatalog` interface:

```java
package com.example.shop.ordering;

import com.example.shop.catalog.ProductCatalog;

public class OrderService {

    private final ProductCatalog products;

    public OrderService(ProductCatalog products) {
        this.products = products;
    }

    public boolean mayOrder(Long productId) {
        return products.existsById(productId);
    }
}
```

`catalog.internal` implements `ProductCatalog` itself and can continue using the repository inside the module. Then the inter-module edge `ordering → catalog` still exists, but points to the **public API**. If no other architectural violations remain, `verify()` can complete normally.

A pitfall to avoid is moving repositories/entities up to the root package just so the test stops throwing an exception. That widens the public API and increases coupling instead of addressing the design cause.

## 5. Example 2: Dependency Cycles Also Throw an Exception

Consider two modules:

- `ordering.OrderService` uses `payment.PaymentService`.
- `payment.PaymentService` uses `ordering.OrderLookup`.

```mermaid
flowchart LR
    O["ordering"] -->|"OrderService uses PaymentService"| P["payment"]
    P -->|"PaymentService uses OrderLookup"| O
```

Even though `PaymentService` and `OrderLookup` both belong to public APIs according to package structure, the graph now has a cycle `ordering → payment → ordering`. Consequently, `verify()` can still **throw an exception due to a cycle violation**.

Key characteristic to remember: an architectural error **is not necessarily a Java compilation error or a Spring bean startup error**. Two modules might work fine in certain runtime flows while still having a cyclic dependency at the Java type level. Conversely, two beans in the same module can form a runtime constructor cycle without creating a cycle **between application modules**.

When resolving a cycle, identify the static edges forming the closed path and redesign responsibilities: invert the dependency via an appropriate port/interface, coordinate in the business-owning module, or communicate via events when aligned with requirements. Adding `allowedDependencies` does not disable cycle checking.

## 6. Example 3: Violating `allowedDependencies`

The team wants `ordering` to call only `catalog`. In `ordering/package-info.java`:

```java
@ApplicationModule(allowedDependencies = "catalog")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

If `ordering.OrderService` references `payment.PaymentService`, the `ordering → payment` relationship violates the allowed list. `PaymentService` may be `payment`'s public API, yet the `payment` module is not in `ordering`'s `allowedDependencies`.

When `verify()` is called, the test will fail if the violating relationship is detected. The fix is not always adding `payment` to the list: you must evaluate whether the new dependency direction is truly an accepted architectural decision. You may need to relocate responsibilities, use an appropriate contract, or use events.

Named interfaces can also be verified within these restrictions. For example, `allowedDependencies = "payment::spi"` allows only the scope of the `spi` named interface of the `payment` module; it does not mean allowing every type in `payment`'s default API or internal packages.

## 7. How Does JUnit Turn the Exception into a Test Result?

A **correct** architecture test needs no `assertEquals`, `assertTrue`, or `assertThrows`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When running this test:

| Architectural state | Behavior of `verify()` | JUnit records |
| --- | --- | --- |
| No violations detected | Completes normally | **Passed** if the test has no other errors |
| Inter-module dependency cycle present | Throws exception | **Failed** |
| Accesses internal API of another module | Throws exception | **Failed** |
| Dependency outside `allowedDependencies` | Throws exception | **Failed** |
| Test catches and ignores the exception | Exception swallowed inside test | **May falsely report Passed** |

JUnit treats an unhandled exception as test failure. Hence, there is no need to write an assertion checking that the method "returns `true`".

If you want to make the intent explicit in code, you can use `assertDoesNotThrow` with an `Executable`, though that is a **stylistic choice**, not a requirement for JUnit to detect errors:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

@Test
void architecturePassesVerification() {
    ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
    assertDoesNotThrow(modules::verify);
}
```

For standard architecture tests, calling `modules.verify()` directly is simpler and still ensures JUnit reports failures accurately.

### Mistake: Catching and Ignoring the Exception

This is an example you **should not use** for a quality gate:

```java
@Test
void incorrectlyIgnoresViolations() {
    ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

    try {
        modules.verify();
    } catch (RuntimeException exception) {
        System.err.println(exception.getMessage());
        // Wrong: does not rethrow, test finishes normally.
    }
}
```

If `verify()` throws an exception matched by the `catch` block, the test can still finish successfully. CI could report green even though module boundaries are broken. Logging **does not replace** failing the test.

Recommended practice: **do not catch exceptions** in architecture tests. If you truly need extra context via logging, you must **rethrow the exception** or explicitly fail the test.

### When Does `assertThrows` Make Sense?

`assertThrows` is appropriate in a **separate test** verifying that an intentionally broken architectural fixture is detected. In that case, the test is designed to **expect an exception**.

However, do not wrap `verify()` of the **real application** with `assertThrows` and treat it as a quality gate. Doing so inverts the meaning: an application with violations would pass the test because the exception matches what the test expected. The application's architecture verification test must require **zero violations**.

## 8. What Happens When There Are Multiple Violations?

A module graph can simultaneously contain:

- `ordering` accessing `catalog.internal.ProductJpaRepository`.
- `ordering` depending on `payment` against `allowedDependencies`.
- `payment` depending back on `ordering`, forming a cycle.

`verify()` can detect and report one or more issues according to the aggregation behavior of the version/verification component in use. Users **should not assume** each run reports only a single violation, nor depend on the order of error statements.

When reading the report:

1. Identify the **source/target modules** and **Java types** causing each relationship.
2. Classify by rule: **dependency cycle**, **internal package access**, or **outside allowed list**.
3. Prioritize fixing at **boundaries and business responsibilities**, rather than opening packages wholesale or changing config just to pass the test.
4. Re-run `verify()` after changes; continue resolving any remaining violations.
5. Run related behavioral tests because changing dependency relationships can affect wiring, transactions, or events.

Do not verify correctness by comparing the entire `exception.getMessage()` against a hardcoded string. The message is helpful for humans, but its formatting and level of detail can change.

## 9. Do Not Confuse `verify()` with `@ApplicationModuleTest`

What `verify()` confirms is **compliance with module architecture**, not that business logic runs successfully. `@ApplicationModuleTest` tests verify a single module's behavior in an appropriate Spring context; event, database, and integration tests verify other aspects of the system.

| Check | How does failure usually manifest? | Issue detected |
| --- | --- | --- |
| `ApplicationModules.verify()` | Throws exception at verification call | Dependency cycles, internal API access, invalid dependency direction |
| `@ApplicationModuleTest` | Assertion failure, context/wiring error, or business exception | Beans or logic within module scope fail to operate properly |
| Event testing | Scenario/assertion failure, missing event, or faulty listener | Events are not published/consumed as expected |
| Database testing | Query/assertion/transaction failure | Incorrect mappings, repositories, transactions, or data |
| Integration/contract test | Wrong response, timeout, contract error, or unexpected outcome | Incorrect interaction with external modules, services, or infrastructure |

An application can **pass `verify()` yet fail event tests**, because proper dependency organization does not guarantee events are sent at the right time or listeners have correct logic. Conversely, all integration tests can pass while the source code still accesses an internal repository against design.

`verify()` also does not guarantee detecting all dynamic coupling: HTTP URLs as strings, reflection, shared databases, or message brokers do not necessarily create Java type dependency edges. Architecture reviews and supplementary integration tests are required.

## 10. Which Failure Signal Drives the CI Quality Gate?

Place `ModuleArchitectureTests` in the project's standard test suite:

```bash
# Maven Wrapper
./mvnw test

# Or Gradle Wrapper
./gradlew test
```

Chain of outcomes when a violation exists:

```mermaid
flowchart LR
    CHANGE["Change in pull request"] --> BUILD["Maven / Gradle runs tests"]
    BUILD --> VERIFY["JUnit calls verify()"]
    VERIFY -->|"Exception"| FAILED["JUnit test FAILED"]
    FAILED --> JOB["CI job fails"]
    JOB --> BLOCK["Required check blocks merge"]
    VERIFY -->|"No violations"| REST["Continue running module / event / DB / integration tests"]
    REST -->|"All pass"| OK["Eligible to merge"]
    REST -->|"Errors"| JOB
```

For verification to genuinely prevent regressions:

- The test must **be discovered and executed** by the test command on CI.
- Exceptions from `verify()` must **be allowed to fail the test**, not swallowed in `try/catch`.
- CI must **treat the test job as a required condition** on protected branches.
- Related behavioral/integration tests must also run, so dependency-fixing refactors do not break business logic.

There is no need to manually call `System.exit(1)` in a test or check a returned boolean. JUnit and build tools already translate test failures into failed job outcomes.

## 11. Practice: Predict Green or Red Tests

Suppose the application has modules `catalog`, `ordering`, and `payment`; `ordering` declares `allowedDependencies = "catalog"`. `ProductCatalog` is in the `catalog` root package, while `ProductJpaRepository` is in `catalog.internal`.

| Scenario | Can `verify()` throw an error? | Reason |
| --- | --- | --- |
| `ordering` uses `catalog.ProductCatalog` with no other errors | Not for this relationship | Public API, allowed target module. |
| `ordering` uses `catalog.internal.ProductJpaRepository` | **Yes** | Accesses an unpublished API of `catalog`. |
| `ordering` uses `payment.PaymentService` | **Yes** | `payment` is outside `allowedDependencies`. |
| `ordering → catalog → ordering` | **Yes** | Application module cycle, even though types are public. |
| `catalog.internal` uses `catalog`'s own repository | Not for this relationship | Not an inter-module dependency. |
| `modules.verify()` throws an error, but the test catches and ignores it | Still throws internally | **JUnit may falsely report Passed** because the error never escapes. |

**Question 1:** Can you write `boolean valid = modules.verify();` to handle architectural errors with `if (valid)`?

**Answer:** No. `verify()` is not an API returning a boolean validity flag. The proper usage is to call the verification and let the exception signal failure.

**Question 2:** Without writing `assertTrue`, how does JUnit know the `verify()` test failed?

**Answer:** JUnit automatically marks a test as failed when an unhandled exception escapes the test method.

**Question 3:** Should you wrap `verify()` with `assertThrows` in the architecture verification test of the application under development?

**Answer:** No. `assertThrows` accepts the exception as the expected outcome, turning violations into passing tests. Only use it in a dedicated test fixture intentionally having a broken architecture to test the detection mechanism.

**Question 4:** Is `verify()` passing sufficient to confirm ordering, payment, and event logic are correct?

**Answer:** Not yet. `@ApplicationModuleTest`, unit tests, event tests, database tests, and integration tests are required as needed.

**Question 5:** If CI stays green when an architectural violation exists, what should you check?

**Answer:** Check whether the JUnit test is actually being executed by CI, whether the exception is caught and ignored, whether the job is required to pass before merging, and whether module detection/verification rules match the intended scope.

**Takeaway for Test Authors and Reviewers:**

- **`verify()` completes normally** when no violations are detected; it **throws an exception** when an architectural violation exists.
- **Do not use `if (verify())` or `assertTrue(verify())`** as if the method returned a `boolean`.
- **Do not swallow exceptions**; JUnit needs to see the error to mark the test as failed.
- **Read the offending relationships**, without hardcoding messages or assuming violation ordering.
- **Put the test into required CI checks** and combine behavioral, event, data, and integration tests.

Used this way, `ApplicationModules.verify()` becomes an **architecture verification quality gate**: boundary-violating dependencies are not only flagged during development, but also fail pull requests when CI is strictly configured. `@ApplicationModuleTest` and event/database/integration tests add the necessary protective layer so architecturally sound changes also work properly in business behavior.
