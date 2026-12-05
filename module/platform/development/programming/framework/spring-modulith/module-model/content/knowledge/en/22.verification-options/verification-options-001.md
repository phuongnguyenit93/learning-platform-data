# `VerificationOptions` Controls Verification

`ApplicationModules.verify()` checks the architectural rules of a modular monolith. When you need to add project-specific rules or adjust the additional checks automatically registered by Spring Modulith, you can pass `VerificationOptions` to `verify(...)` or `detectViolations(...)`.

`VerificationOptions` does not replace the application module model and is not a switch to turn off all verification. It controls **the additional checks** executed alongside Spring Modulith's core rules. Core rules such as an acyclic module graph, accessing the public API instead of internal packages, and `allowedDependencies` remain the foundation of module verification.

## 1. When Do You Need VerificationOptions?

Suppose a retail application has the modules `catalog`, `orders`, and `inventory`. Spring Modulith can verify the basic module rules:

- Dependencies between application modules do not form cycles.
- A module only accesses the public API of other modules, not internal packages of closed modules.
- If a module declares `allowedDependencies`, its actual dependencies must be in the allowed list.

Beyond those rules, a project may want to verify additional principles, for example:

- Controllers must not depend directly on repositories.
- The web package only calls application services and does not access persistence.
- The domain model does not depend on Spring MVC or JPA.
- DDD or hexagonal architecture rules provided by jMolecules must be enforced.

`VerificationOptions` lets you combine these additional rules into the application module verification run. As a result, the team can keep codebase-specific principles in the same architecture check step.

## 2. Understanding the Verification Layers

You should distinguish between two groups of rules:

| Group | Examples | Role of VerificationOptions |
|---|---|---|
| Spring Modulith core rules | No module cycles; no internal package access; comply with `allowedDependencies` | Still executed when calling `verify(options)` |
| Additional checks | Custom ArchUnit `ArchRule`s; jMolecules DDD checks if the library is on the classpath | Can be kept by default, appended, replaced, or disabled via options |

This point is crucial: calling `withoutAdditionalVerifications()` does not stop Spring Modulith from checking for module cycles or internal package access. That method only disables the group of additional checks registered by default.

## 3. Creating Default Options

Create `VerificationOptions` using the static `defaults()` method:

```java
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults();
```

`defaults()` creates the default options. If jMolecules checks are present on the classpath, they are also included in the default group of additional checks.

When you only want the default behavior, you do not need to pass options:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Or you can pass explicitly created options:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.verify(VerificationOptions.defaults());
```

Both approaches keep the default verification targets. Creating options explicitly is useful when preparing to add or adjust rules in the next step.

## 4. Adding Custom ArchRules While Keeping Default Checks

Spring Modulith uses ArchUnit for structural analysis and allows registering additional `ArchRule`s. The `andAdditionalVerifications(...)` method adds new rules on top of the default additional checks.

For example, a project wants to ensure the web package of the `orders` module does not depend directly on the persistence package:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.VerificationOptions;

ArchRule webMustNotAccessPersistence = noClasses()
        .that().resideInAPackage("..orders.web..")
        .should().dependOnClassesThat()
        .resideInAPackage("..orders.persistence..");

VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(webMustNotAccessPersistence);
```

Apply the options to the model:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
modules.verify(options);
```

At that point, the verification run includes Spring Modulith's core rules, the default additional checks selected from the classpath, and the project's `webMustNotAccessPersistence` rule.

You can pass multiple `ArchRule`s in a single call:

```java
ArchRule domainMustNotDependOnSpring = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("org.springframework..");

VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                webMustNotAccessPersistence,
                domainMustNotDependOnSpring);
```

`andAdditionalVerifications(...)` is the right choice when you want to extend the existing rule set while keeping the default additional checks.

## 5. Replacing the Additional Checks Set with withAdditionalVerifications

`withAdditionalVerifications(...)` has a different meaning from `andAdditionalVerifications(...)`. It defines the set of additional checks to run and **removes the default registered additional checks**.

For example:

```java
VerificationOptions options = VerificationOptions.defaults()
        .withAdditionalVerifications(webMustNotAccessPersistence);

ApplicationModules.of(ShopApplication.class).verify(options);
```

In this configuration, the set of additional checks is replaced with `webMustNotAccessPersistence`. Spring Modulith's core rules are still executed; what gets replaced are the default additional checks, such as the jMolecules integration if they were registered in the default options.

Use `withAdditionalVerifications(...)` when you intentionally want to control the entire set of additional checks. If your goal is only to add a project rule, use `andAdditionalVerifications(...)` to avoid accidentally dropping existing checks.

## 6. Disabling Default Additional Checks

`withoutAdditionalVerifications()` creates options that disable the default registered additional checks:

```java
VerificationOptions options = VerificationOptions.defaults()
        .withoutAdditionalVerifications();

ApplicationModules.of(ShopApplication.class).verify(options);
```

This case can be useful when a team needs to isolate a verification run for diagnostics or does not yet want to enforce additional integration rules. However, it does not skip Spring Modulith's core rules.

You should not use this method as a long-term fix for an architecture violation. If an additional rule reports an error, read the violation, identify the offending class, and decide whether that rule truly fits the project's architecture.

## 7. Comparing the Three Customization Methods

| Method | Effect on Default Additional Checks | When to Use |
|---|---|---|
| `andAdditionalVerifications(rule)` | Keeps and appends | Want to add custom ArchRules while keeping jMolecules or default rules |
| `withAdditionalVerifications(rule)` | Replaces the default additional set with the passed set | Want to define the entire group of additional checks yourself |
| `withoutAdditionalVerifications()` | Disables the default registered additional group | Only want to run Spring Modulith's core rules in an intentional check |

Do not confuse `withAdditionalVerifications(...)` with `andAdditionalVerifications(...)`. The difference between "replace" and "append" can cause a DDD or custom architecture check suite to disappear if you choose the wrong method.

## 8. Using Options with ApplicationModules.verify()

A JUnit test can centralize the options configuration in one place:

```java
package com.example.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ModularityTests {

    private static final ArchRule WEB_MUST_NOT_ACCESS_PERSISTENCE = noClasses()
            .that().resideInAPackage("..orders.web..")
            .should().dependOnClassesThat()
            .resideInAPackage("..orders.persistence..");

    @Test
    void verifiesModuleStructureAndProjectRules() {
        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(WEB_MUST_NOT_ACCESS_PERSISTENCE);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

This test combines Spring Modulith's module checks with the project's layering rule. When a web class depends directly on a repository, the additional ArchUnit rule will detect the violation. When a module accesses an internal package of another module or forms a cycle, Spring Modulith's core rules will detect the corresponding issue.

The ArchUnit rule in the example uses package patterns. Adjust the patterns to match your project's actual structure and keep the scope narrow enough so each rule expresses a single meaningful architectural principle.

## 9. Retrieving the Violations List for Detailed Handling

`verify(options)` is the concise way to run verification and fail the test when violations are found. If you want to access the violations for analysis or filtering, use `detectViolations(options)`:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

var violations = modules.detectViolations(options);

violations.throwIfPresent();
```

`detectViolations(...)` returns `Violations` for further processing. You can use that result when you need to display a report, filter certain violations by policy, or decide when to call `throwIfPresent()`.

The two methods have one execution difference:

- `verify(options)` performs verification if the check has not yet been run on that `ApplicationModules` instance.
- `detectViolations(options)` always re-runs the checks and returns the result, even if `verify()` was called earlier.

Therefore, if you want to re-evaluate the same model with different options after calling `verify()`, create a new `ApplicationModules` or call `detectViolations(options)` to force a re-run.

## 10. VerificationOptions Is Not a Tool for Excluding Modules or Dependencies

Several other APIs also affect the analysis process, but serve different purposes:

| API/Configuration | Purpose |
|---|---|
| `VerificationOptions` | Customizes the additional checks when verification runs |
| `ApplicationModules.of(Class, DescribedPredicate)` | Ignores types or packages from application module inspection |
| `@ApplicationModule(allowedDependencies = …)` | Declares which modules/named interfaces the source module is allowed to depend on |
| `@ApplicationModule(type = Type.OPEN)` | Relaxes access rules for internal sub-packages of an opened module |
| `ApplicationModules.verify()` | Runs the verification rules on the module model |

If a dependency is forbidden by `allowedDependencies`, adding `VerificationOptions` does not automatically allow that dependency. If a type resides in an internal package, options do not turn that package into a public API either. Change the module structure or metadata if you want to change boundaries; only use options to customize additional checks.

## 11. Choosing the Right Configuration

Choose the method based on your goal:

1. **Only need default module checks:** call `ApplicationModules.of(...).verify()`.
2. **Want to keep default checks and add custom rules:** use `VerificationOptions.defaults().andAdditionalVerifications(...)`.
3. **Want to replace the default additional checks group:** use `withAdditionalVerifications(...)` and document the reason clearly in the test or configuration.
4. **Want to temporarily disable default additional checks for diagnostics:** use `withoutAdditionalVerifications()` within an intentional test scope.
5. **Want to analyze violations instead of failing immediately:** use `detectViolations(options)` and process the `Violations` object.

For most projects, the safe choice to extend the verification suite is `defaults().andAdditionalVerifications(...)`. This keeps the existing additional checks on the classpath and adds the team's own principles. Only replace or disable them when the team clearly understands which checks will no longer run.

References: [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html), [VerificationOptions Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html), [ApplicationModules Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html).
