# Keeping Architecture Tests Independent and Easy to Diagnose

Architecture tests exist to protect specific architectural rules, such as ensuring the dependency graph has no cycles, modules only access exposed APIs, or the domain layer does not depend on the web layer. When each test verifies a clear rule group with a descriptive name and accurate package scope, the development team can identify the root cause of failures much faster.

With Spring Modulith, module boundary checks using `ApplicationModules.verify()` should be separated from application-specific layering rules when those can be verified independently with ArchUnit. These tests typically do not need to initialize a Spring `ApplicationContext`, database, or message broker. They only need to analyze compiled code structure, so they can run quickly and reliably in CI.

After this lesson, you will be able to:

- Organize architecture tests independently from integration tests and Spring context tests.
- Separate module boundary verification from custom layering rules.
- Name `ArchRule` instances so error messages clearly state the violated rule.
- Narrow package patterns to avoid matching classes outside the intended scope.
- Choose between standalone `ArchRule.check()` and `VerificationOptions` integrated with Spring Modulith.
- Avoid shared test state that makes results depend on test execution order.

## 1. Each architecture test should protect one clear intent

A good architecture test answers one specific question:

- Is the module graph acyclic?
- Does any module access internal packages of another module?
- Does the domain layer depend on web adapters?
- Does the application layer depend on bootstrap configuration?
- Does an adapter directly call an adapter in another module?

If all rules are combined into one large test, a single failure can produce many messages that are hard to categorize. Separating test groups by intent lets the test name point directly to the area to inspect first.

For example, use a dedicated test for Spring Modulith's module rules:

```java
package com.acme.shop.architecture;

import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void applicationModulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test focuses on module arrangement: cycles, package access rights, and declared `allowedDependencies`. The test name clearly indicates that it verifies boundaries between application modules.

## 2. Keep architecture tests independent of the Spring context

`ApplicationModules.of(ShopApplication.class)` analyzes the codebase to construct the module model. This call does not require starting a Spring Boot application context. Therefore, a basic architecture test typically only needs JUnit and Spring Modulith core.

There is no need to add `@SpringBootTest` to tests that only verify packages and the dependency graph:

```java
@SpringBootTest
class ModuleStructureTests {

    @Test
    void applicationModulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The `@SpringBootTest` annotation forces the test to initialize a context, which can pull in auto-configuration, bean wiring, environment settings, and infrastructure connections. Those components are unnecessary for static structure checks and can cause tests to run slowly or fail due to an external service unrelated to the rule under test.

A static architecture test should have these characteristics:

- Does not initialize an `ApplicationContext` if it only checks package structure and type dependencies.
- Requires no database, broker, external filesystem, or HTTP service.
- Does not depend on profiles or environment variables to determine the outcome of a static rule.
- Does not need to run after another test that creates data or sets up state.
- Runs deterministically on the same codebase and produces the same result.

`@ApplicationModuleTest` serves a different purpose: it creates a test context for a module and selected dependencies to test bean behavior, events, or integration within a module. Use it for module integration tests; use `ApplicationModules.verify()` for static architecture tests.

## 3. Separate module boundary tests from layering rules

Spring Modulith checks application module boundaries. ArchUnit allows teams to define custom rules inside modules or across layers.

For example, the project wants the domain model not to depend on web adapters. This rule is not synonymous with module boundaries, because both the `domain` and `web` packages may reside in the same application module.

```java
package com.acme.shop.architecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DomainLayerArchitectureTests {

    private static final ArchRule DOMAIN_MUST_NOT_DEPEND_ON_WEB = noClasses()
            .that().resideInAPackage("com.acme.shop..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.acme.shop..web..")
            .as("domain code must not depend on web adapters");

    @Test
    void domainDoesNotDependOnWeb() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.acme.shop");

        DOMAIN_MUST_NOT_DEPEND_ON_WEB.check(classes);
    }
}
```

`ClassFileImporter` loads the Java types in the application package for ArchUnit to analyze. `ArchRule.check(classes)` executes only the declared rule. On violation, ArchUnit's message states the rule name and the invalid dependencies.

With this organization, results can be cleanly distinguished:

| Test | Scope |
|---|---|
| `ModuleStructureTests` | Boundaries between application modules per Spring Modulith |
| `DomainLayerArchitectureTests` | Domain layer does not depend on web layer |
| `ApplicationLayerArchitectureTests` | Application layer does not depend on bootstrap or concrete adapters |
| `AdapterArchitectureTests` | Custom rules between adapters |

If a layering rule fails, its test tells you the exact invariant that was broken without needing to read through the entire module verification report.

## 4. Name rules and scope packages so errors are clear

Variable or rule names should describe the architectural condition in the team's terminology. ArchUnit supports `.as(...)` to provide a rule description:

```java
private static final ArchRule APPLICATION_MUST_NOT_DEPEND_ON_BOOTSTRAP = noClasses()
        .that().resideInAPackage("com.acme.shop..application..")
        .should().dependOnClassesThat()
        .resideInAPackage("com.acme.shop..bootstrap..")
        .as("application code must not depend on bootstrap configuration");
```

The name `APPLICATION_MUST_NOT_DEPEND_ON_BOOTSTRAP` conveys the invariant in code; the `.as(...)` description appears in the error report so readers know what the rule protects.

Package scopes must also be precise. The pattern `..domain..` can match every package containing a `domain` segment in the imported namespace. If the project includes multiple applications or libraries on the same classpath, restrict the root, such as `com.acme.shop..domain..`.

Do not write a rule like:

```java
noClasses().should().dependOnClassesThat().resideInAnyPackage("..internal..", "..impl..");
```

for the entire codebase if valid `internal` packages exist within the same module or external libraries. Overly broad rules easily produce false positives and erode team trust in architecture tests. Clearly define the source classes, target classes, and boundaries the team wants to protect.

## 5. One test per independent rule

If there are multiple layering rules, place each rule in its own test or in a test class grouped by layer. For example:

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ApplicationLayerArchitectureTests {

    private static final ArchRule APPLICATION_MUST_NOT_DEPEND_ON_WEB = noClasses()
            .that().resideInAPackage("com.acme.shop..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.acme.shop..web..");

    private static final ArchRule APPLICATION_MUST_NOT_DEPEND_ON_BOOTSTRAP = noClasses()
            .that().resideInAPackage("com.acme.shop..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.acme.shop..bootstrap..");

    @Test
    void applicationDoesNotDependOnWeb() {
        APPLICATION_MUST_NOT_DEPEND_ON_WEB.check(importedClasses());
    }

    @Test
    void applicationDoesNotDependOnBootstrap() {
        APPLICATION_MUST_NOT_DEPEND_ON_BOOTSTRAP.check(importedClasses());
    }

    private JavaClasses importedClasses() {
        return new ClassFileImporter().importPackages("com.acme.shop");
    }
}
```

Each test has its own name and executes only one rule. When a test fails, the test name and rule name pinpoint the violated invariant. You can split each rule group into its own class if you want CI reports to be shorter and easier to navigate.

## 6. When should you integrate rules with `VerificationOptions`?

If you want custom ArchUnit rules to run in the same Spring Modulith module model verification pass, register them using `VerificationOptions`:

```java
import com.acme.shop.ShopApplication;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ModuleAndLayerVerificationTests {

    @Test
    void verifiesModuleBoundariesAndDomainLayer() {
        ArchRule domainMustNotDependOnWeb = noClasses()
                .that().resideInAPackage("com.acme.shop..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop..web..")
                .as("domain code must not depend on web adapters");

        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(domainMustNotDependOnWeb);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

`andAdditionalVerifications()` retains default additional verifications and appends custom rules. This approach fits when you want a single architecture gate verifying both module boundaries and layering.

However, when multiple custom rules are passed in a single verify call, the report can contain multiple violation groups at once. If the goal is diagnosing each invariant independently, you can evaluate each `ArchRule` with `check()` as shown in the previous section. If the goal is a consolidated architecture gate, `VerificationOptions` keeps rules managed alongside the module model.

`withAdditionalVerifications()` replaces the default additional verification group; only use it when intending to replace the additional rule set. Spring Modulith's core checks still execute.

## 7. Avoid order and state dependencies between tests

Each test should construct the objects it needs and be able to run independently. Do not share an already verified `ApplicationModules` instance across tests that need to run different option sets.

For example, the following test can cause confusion when reusing the same instance:

```java
class SharedModuleModelTests {

    private static final ApplicationModules MODULES =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void verifiesDefaultRules() {
        MODULES.verify();
    }

    @Test
    void verifiesCustomRules() {
        MODULES.verify(customOptions());
    }
}
```

`verify()` may not re-run verification if that instance has already been verified. Therefore, the second test risks not running the option set it intends to check. Test execution order can also affect the outcome.

Create a new module model in each test:

```java
@Test
void verifiesDefaultRules() {
    ApplicationModules.of(ShopApplication.class).verify();
}

@Test
void verifiesCustomRules() {
    ApplicationModules.of(ShopApplication.class).verify(customOptions());
}
```

Or use `detectViolations(options)` when you need to run verification with specific options and obtain a `Violations` object for processing. This API runs the check on every call. Do not use static mutable state to store the result of one check for another test.

## 8. Make error reports helpful

An easily diagnosable architecture test should help readers quickly answer three questions:

1. Which rule was violated?
2. Which class or package caused the violation?
3. Why does that rule exist?

You can improve reports by:

- Using test names that describe the invariant, e.g., `domainDoesNotDependOnWeb`.
- Using `.as("...")` to give `ArchRule` a clear description.
- Restricting package patterns to the application namespace.
- Having one test run one rule when detailed diagnosis is needed.
- Preserving the original ArchUnit or Spring Modulith violation messages; avoid catching exceptions only to return a generic boolean assertion.
- Not ignoring all violations via broad filters just to make CI green.

Example of what not to do:

```java
@Test
void architectureIsFine() {
    try {
        ApplicationModules.of(ShopApplication.class).verify();
    } catch (Exception ignored) {
        assertTrue(true);
    }
}
```

This test swallows architecture errors and always passes, so it no longer protects any invariant. Let the exception propagate so JUnit marks the test failed with the original message.

## 9. Where should architecture tests live in the project?

An easy-to-find test source set layout can look like this:

```text
src/test/java
└── com/acme/shop
    ├── architecture
    │   ├── ModuleStructureTests.java
    │   ├── DomainLayerArchitectureTests.java
    │   └── ApplicationLayerArchitectureTests.java
    ├── order
    │   └── OrderServiceTests.java
    └── inventory
        └── InventoryModuleTests.java
```

The `architecture` group holds static tests applying across the whole application. Business or module integration tests sit near their corresponding modules so developers can locate them easily. This is an organizational convention, not a mandatory Spring Modulith structure.

A CI pipeline can run test groups in order:

1. Architecture tests to detect package and dependency violations early.
2. Unit tests for business logic.
3. `@ApplicationModuleTest` for behavior and interactions inside a module.
4. Integration tests for databases, brokers, and external systems.

They can run in parallel if the build configuration permits and tests do not share mutable resources. Static architecture tests generally do not need to wait for a database or broker to be ready.

## 10. Checklist for maintainable architecture tests

- [ ] Each test has a name expressing a single architectural invariant.
- [ ] Module boundary tests use `ApplicationModules.of(...).verify()`.
- [ ] Independent layering rules are verified with `ArchRule.check()` when appropriate.
- [ ] Custom rules have a clear `.as(...)` description.
- [ ] Package patterns are scoped properly to the application's namespace.
- [ ] Static tests do not initialize a Spring context or depend on external infrastructure.
- [ ] Verified `ApplicationModules` instances are not reused with different options.
- [ ] Exceptions are not swallowed and all violations are not ignored.
- [ ] Architecture tests run automatically in CI.

## 11. Summary

Keep architecture tests independent by separating module boundary verification from custom layering rules, avoiding Spring context initialization when only static code analysis is needed, and letting each test guard one clear invariant. Use `ApplicationModules.verify()` for module boundaries; use `ArchRule.check()` for standalone rules; use `VerificationOptions` when integrating custom rules into the same Modulith verification pass. Name rules with `.as(...)`, narrow package patterns, create a fresh module model for each check with different options, and preserve original error messages. Small, deterministic, and readable tests help CI pinpoint the exact architectural rule that needs attention.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API – `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API – `VerificationOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [ArchUnit User Guide – Writing Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
