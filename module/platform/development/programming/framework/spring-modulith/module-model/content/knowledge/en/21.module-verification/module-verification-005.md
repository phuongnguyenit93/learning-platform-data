# verify() Throws an Exception on Violations

`ApplicationModules.verify()` is the checkpoint for Spring Modulith's architectural rules. When the module model has violations, this method throws `org.springframework.modulith.core.Violations`. It is an exception extending `RuntimeException` that holds information about the detected violations. Therefore, a test calling `verify()` fails immediately at the call if the module structure does not satisfy the rules.

This turns architectural conventions into an automatically testable condition during tests and builds. Instead of manually inspecting a dependency graph, the development team can rely on Spring Modulith to detect cycles, internal package access, or dependencies outside the allowed list.

## 1. Calling verify() to Validate the Module Model

Build the model from the Spring Boot application class and call `verify()`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.verify();
```

If there are no violations, `verify()` returns the `ApplicationModules` instance itself so you can continue working with the model. If there are architectural violations, the method throws `Violations` and execution stops at the call unless the exception is caught by the caller.

In real projects, place this call inside an architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleVerificationTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

JUnit marks the test as failed if `Violations` escapes the test method. When run via Gradle or Maven, the test failure fails the test task and can block the CI pipeline.

## 2. The Specific Exception Is Violations

`Violations` is not a generic name for any application error. It is a dedicated Spring Modulith exception type declared as a subclass of `RuntimeException` and used to aggregate architectural violations.

The API provides useful methods:

| API | Meaning |
|---|---|
| `getMessage()` | Aggregated message of the exception |
| `getMessages()` | List of messages for individual violations |
| `hasViolations()` | Indicates whether the collection contains any violations |
| `filter(predicate)` | Creates a new collection containing only violations matching the predicate |
| `throwIfPresent()` | Throws the exception itself if the collection still contains violations |

A single verification run can detect multiple issues. `Violations` collects them into one result so developers can inspect multiple root causes in the same run rather than fixing them one at a time because the first check aborted early.

## 3. Rules Checked by verify()

Spring Modulith checks the following primary rules against the detected module model:

| Rule | Example violation |
|---|---|
| No dependency cycles between modules | `orders` depends on `catalog`, while `catalog` depends back on `orders` |
| Modules only access exposed APIs of other modules | `orders` imports a type from `catalog.internal` while `catalog` is a `CLOSED` module |
| Compliance with `allowedDependencies` when declared | `orders` only allows `catalog`, yet code references `customers` |

For API access rules, the root package and named interfaces are the surfaces exposed according to module configuration. Internal packages of a `CLOSED` module cannot be referenced by other modules. An `OPEN` module has broader internal access rules according to its configuration.

`allowedDependencies` is optional. If a module does not declare an allowlist, the list-based dependency restriction is not applied to that module. When declared, dependencies on other modules must match the permitted entries. Shared module and named interface rules are still handled according to their respective metadata.

If the jMolecules ArchUnit library is on the classpath, Spring Modulith also automatically runs the architectural and Domain-Driven Design verification rules provided by that integration. Therefore, results may include additional checks depending on the project's dependencies.

## 4. Understanding What Happens When verify() Throws

Suppose the `orders` module is permitted to use `catalog`'s API, yet one class imports an internal implementation:

```java
package com.acme.shop.orders;

import com.acme.shop.catalog.internal.ProductRepository;
import org.springframework.stereotype.Service;

@Service
class OrderQuery {

    private final ProductRepository repository;

    OrderQuery(ProductRepository repository) {
        this.repository = repository;
    }
}
```

Java can compile this snippet if `ProductRepository` and the corresponding constructor have sufficient visibility. However, Java-level accessibility does not imply dependency permission between application modules. When running:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Spring Modulith detects that `orders` accesses an internal package of `catalog` and throws `Violations`. The architecture test fails, indicating that code is bypassing the established API boundary.

Other common causes include:

- A module adds a new dependency without updating `allowedDependencies`.
- A package move places a public type into an internal package or vice versa.
- Two modules begin referencing each other and form a cycle.
- A named interface is renamed while a consumer module still references the old configuration.

The exception signals that architectural verification failed. It does not automatically fix dependencies or decide which module should own a contract. Developers need to trace back to the source code, determine the intended dependency direction, and adjust packages, APIs, or module metadata.

## 5. Retrieving Violations Without Throwing Immediately

If you need to display or process violations before deciding to throw, use `detectViolations()` instead of `verify()`:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

Violations violations = modules.detectViolations();

if (violations.hasViolations()) {
    violations.getMessages().forEach(System.err::println);
    violations.throwIfPresent();
}
```

`detectViolations()` returns a `Violations` object even when there are no errors. When no violations exist, `hasViolations()` returns `false` and `throwIfPresent()` does not throw. When errors exist, `getMessages()` lets you log each message before throwing.

One important difference: `detectViolations()` always re-runs the verification steps. `verify()` only runs checks if they have not already been executed on that `ApplicationModules` instance. When you need to actively re-run after changing conditions or experimenting with filters, use `detectViolations()`.

## 6. Filtering Violations Before throwIfPresent()

`Violations.filter(...)` lets you retain only the violations that need handling under a specific policy. The following example keeps violations whose messages mention the `orders` module:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.detectViolations()
        .filter(violation -> violation.hasMessageContaining("orders"))
        .throwIfPresent();
```

`filter()` does not fix module structure and does not remove violations from the codebase. It only produces a filtered result set. If the predicate excludes a violation, `throwIfPresent()` will not throw for the excluded violation.

Filter only when there is a clear policy, such as a set of violations temporarily approved during a migration. Do not filter merely to turn a test green, as the pipeline will no longer properly protect architectural boundaries. Document the reason, scope, and removal criteria for any temporary exception.

## 7. Customizing VerificationOptions

`verify()` and `detectViolations()` have overloads accepting `VerificationOptions`. Options allow adjusting additional checks executed according to the classpath and registering extra architectural rules.

For example, the Spring Modulith documentation uses jMolecules' Hexagonal Architecture rules:

```java
var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(
        VerificationDepth.STRICT);

var options = VerificationOptions.defaults()
        .withAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(options);
```

This example requires the appropriate jMolecules dependency and imports. If the project does not use jMolecules, you can use `VerificationOptions.defaults()` and Spring Modulith's standard module verification rules.

When changing options, be explicit about whether you are adding, replacing, or disabling a verification step. Overly broad customization can stop some default checks from running. Check the API and documentation for the exact Spring Modulith version used by your project.

## 8. Integrating verify() into the Development Workflow

A small architecture test can live alongside unit tests and execute on every pull request:

```text
Developer changes code
        │
        ▼
Architecture test calls ApplicationModules.verify()
        │
        ├── No violations ────> Test PASS ──> CI continues
        │
        └── Violations found ─> Violations ──> Test FAIL ──> CI stops
```

Place the test in the regular test source set so the build tool runs it automatically. When the test fails, read all messages in `Violations`, group errors by source and target module, and fix the root cause in packages or API contracts.

Practical resolution workflow:

1. Re-run the architecture test to gather the latest messages.
2. Identify the violated rule: cycle, internal access, or `allowedDependencies`.
3. Locate the source type and target type involved in the code.
4. Decide whether to keep the dependency, expose a contract via a named interface, switch to events, or invert ownership.
5. Update packages, APIs, or metadata accordingly.
6. Re-run `verify()` and related business tests.

Do not catch and ignore `Violations` in an architecture test. If a test catches the exception to verify an intentional violation scenario, the assertion must verify the exact exception and the expected message or violation condition.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `verify()` only returns a boolean | It returns `ApplicationModules` on success and throws `Violations` when violations exist |
| Each violation produces a separate exception | `Violations` is an exception aggregating multiple architectural violations |
| `Violations` is a checked exception | It is a subclass of `RuntimeException` |
| `detectViolations()` throws immediately by itself | It returns the collection; call `throwIfPresent()` if you want to throw when errors remain |
| `verify()` always re-runs every check | `verify()` skips re-running if checks already executed on that instance; `detectViolations()` always runs |
| Compiling code means `verify()` will pass | The Java compiler does not fully enforce application module boundaries |
| Catching the exception resolves the violation | You must fix the structure or establish a controlled exception policy |
| Passing architecture tests proves business logic is right | It verifies architectural rules, not unit or business integration tests |

## 10. Checklist When Handling Violations

- [ ] Architecture test calls `ApplicationModules.of(...).verify()`.
- [ ] When the test fails, all `Violations.getMessages()` entries have been read.
- [ ] Failures have been classified into cycles, API/internal access, or `allowedDependencies`.
- [ ] Source module, target module, and involved types have been identified.
- [ ] Root cause has been fixed in packages, contracts, or module metadata.
- [ ] If using `detectViolations().filter(...)`, the reason and scope of the predicate are documented.
- [ ] `Violations` is never caught and ignored in the architecture verification pipeline.
- [ ] Architecture test has been re-run after fixing.

`verify()` throwing `Violations` provides clear feedback when code no longer respects module boundaries. Combining architecture tests with `detectViolations()` for diagnostics helps teams catch issues early, understand root causes, and keep architectural rules enforced in CI.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Violations API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html)
- [Violation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violation.html)
- [VerificationOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
