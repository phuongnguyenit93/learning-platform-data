# Registering Additional Verifications

Spring Modulith provides `VerificationOptions` to customize the architectural verification rules that run alongside `ApplicationModules.verify()` or `detectViolations()`. In addition to core checks for module cycles, API access, and `allowedDependencies`, you can register custom ArchUnit `ArchRule`s to enforce application-specific conventions.

For example, a team may want to ensure classes in the `domain` package do not depend on the `web` package, or apply Hexagonal Architecture rules from jMolecules. These rules execute in the same verification pass over the module model, allowing architecture tests to check both Spring Modulith rules and custom architectural conventions.

After this lesson, you will be able to:

- Explain the role of `VerificationOptions`.
- Register custom `ArchRule`s using `andAdditionalVerifications()`.
- Distinguish `andAdditionalVerifications()` from `withAdditionalVerifications()`.
- Understand default additional verifications from jMolecules when the library is on the classpath.
- Disable default additional verifications when truly needed using `withoutAdditionalVerifications()`.
- Run and handle results using `verify(options)` or `detectViolations(options)`.

## 1. Why Are Additional Verifications Needed?

`ApplicationModules.verify()` checks the module structure rules provided out of the box by Spring Modulith. The core rules include:

- No cycles at the application module level.
- Modules only access types in exposed API packages; references to internal packages of closed modules are rejected.
- If a module declares `allowedDependencies`, dependencies must be in the allowed list.

Spring Modulith can also automatically run additional jMolecules checks if the jMolecules ArchUnit integration library is present on the classpath. `VerificationOptions` lets you adjust that group of additional checks or add project-specific `ArchRule`s.

For example, an application may need conventions beyond module boundaries:

- The domain model does not depend on web controllers.
- An adapter does not directly access repositories belonging to another adapter.
- Classes in the `application` package do not depend on the `bootstrap` package.
- Code structure complies with Hexagonal Architecture or custom layering rules.

These are additional application rules. They do not replace Spring Modulith's core checks.

## 2. `VerificationOptions` and Its Main Methods

`VerificationOptions` belongs to the `org.springframework.modulith.core` package. This class provides methods to configure the set of additional verifications to run:

| Method | Meaning |
|---|---|
| `VerificationOptions.defaults()` | Creates default options; includes jMolecules checks if the corresponding library is on the classpath |
| `andAdditionalVerifications(...)` | Adds `ArchRule`s to the default additional verification group |
| `withAdditionalVerifications(...)` | Sets the additional verification group to run; replaces the default additional verification group |
| `withoutAdditionalVerifications()` | Disables the additional verifications registered by default |

The methods accept one or more `ArchRule`s, or a `Collection<ArchRule>`. `ArchRule` is ArchUnit's abstraction for describing an executable architectural rule over imported Java classes.

Key distinction: the methods above adjust **additional verifications**. They do not disable the core checks Spring Modulith performs for module arrangement such as cycle detection, API package access, and `allowedDependencies`.

## 3. Creating a Custom `ArchRule`

Suppose the application has layered packages:

```text
com.acme.shop
├── order
│   ├── domain
│   ├── application
│   └── web
└── inventory
    ├── domain
    ├── application
    └── web
```

The team's convention is that the domain model must not depend on the web layer. This can be expressed with ArchUnit:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

ArchRule domainMustNotDependOnWeb = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..web..");
```

Read the rule in order:

1. `noClasses()` selects a negative rule: no class in the selected set may violate the condition.
2. `.that().resideInAPackage("..domain..")` selects classes belonging to packages with a `domain` segment.
3. `.should().dependOnClassesThat().resideInAPackage("..web..")` forbids those classes from depending on classes in packages with a `web` segment.

The two dots `..` in ArchUnit package identifiers act as wildcards for package segments. The pattern `..domain..` can match `domain` packages in multiple places in the namespace; if the application has another package also named `domain`, narrow the pattern to a specific root, for example `com.acme.shop..domain..`.

## 4. Adding Rules to Default Verifications

In most cases, you want to keep the default additional verifications and just add custom rules. Create options using `defaults()` and then call `andAdditionalVerifications()`:

```java
import com.acme.shop.ShopApplication;
import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ModularityTests {

    void verifiesApplicationWithCustomRules() {
        ArchRule domainMustNotDependOnWeb = noClasses()
                .that().resideInAPackage("com.acme.shop..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop..web..");

        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(domainMustNotDependOnWeb);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

In the example, Spring Modulith still runs the default additional verifications registered via `defaults()` (including jMolecules rules if present on the classpath), while also running `domainMustNotDependOnWeb`.

You can add multiple rules in the same call:

```java
VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                domainMustNotDependOnWeb,
                applicationMustNotDependOnWeb
        );
```

Name the `ArchRule` variable after the condition it protects. Clear names help readers understand why a test failed without having to decode the entire DSL right away.

## 5. Distinguishing `andAdditionalVerifications()` and `withAdditionalVerifications()`

The two methods have similar names but different behavior.

### Using `andAdditionalVerifications()` to Append to Defaults

```java
VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(domainMustNotDependOnWeb);
```

This method registers the new rule alongside the default additional verifications. This is the appropriate choice when the project wants to extend existing checks.

### Using `withAdditionalVerifications()` to Replace the Default Group

```java
VerificationOptions options = VerificationOptions.defaults()
        .withAdditionalVerifications(domainMustNotDependOnWeb);
```

This method defines the set of additional verifications to run and disables those registered by default. In the example, the `domainMustNotDependOnWeb` rule replaces the default additional verification group, such as the jMolecules group auto-registered if present on the classpath.

Spring Modulith's core checks are still applied when calling `verify(options)`. `withAdditionalVerifications()` is not a way to turn off cycle detection or module boundary verification.

| Need | Selection |
|---|---|
| Keep default additional checks and add project rules | `defaults().andAdditionalVerifications(...)` |
| Run only a project-specified set of additional rules | `defaults().withAdditionalVerifications(...)` |
| Disable default additional verifications | `defaults().withoutAdditionalVerifications()` |

## 6. Disabling Default Additional Verifications

In some cases, a project wants to disable the default registered additional verification group:

```java
VerificationOptions options = VerificationOptions.defaults()
        .withoutAdditionalVerifications();

ApplicationModules.of(ShopApplication.class).verify(options);
```

This disables default additional verifications, such as jMolecules rules automatically enabled when the library is present. Spring Modulith's core module rules still run.

Do not use this option just to make a failing test pass. Before disabling, identify which rule is failing and why. If only one jMolecules rule does not fit, consider intentionally re-selecting the additional verification set and adding a corresponding replacement rule.

## 7. Integrating Hexagonal Architecture Rules from jMolecules

Spring Modulith can integrate with jMolecules ArchUnit to check architectural conventions. Spring Modulith documentation illustrates creating a Hexagonal Architecture rule at the `STRICT` level:

```java
import com.acme.shop.ShopApplication;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(
        VerificationDepth.STRICT
);

var options = VerificationOptions.defaults()
        .andAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(options);
```

`JMoleculesArchitectureRules.ensureHexagonal(...)` creates an `ArchRule` that checks Hexagonal Architecture structure. `VerificationDepth.STRICT` selects the strict checking level. Because `andAdditionalVerifications()` is used, the Hexagonal rule runs alongside the default additional verification group.

The snippet requires the corresponding jMolecules dependency and the API packages matching the dependency version in use. If you only want to check project-specific rules with ArchUnit, you do not need to add jMolecules just to create a regular `ArchRule`.

## 8. Using Options with `detectViolations()`

`verify(options)` throws an exception if violations are detected. If you want to obtain the `Violations` object to filter or process results first, use `detectViolations(options)`:

```java
var modules = ApplicationModules.of(ShopApplication.class);

var violations = modules.detectViolations(options);

violations.throwIfPresent();
```

You can filter the list of violations before deciding whether to throw an error:

```java
modules.detectViolations(options)
        .filter(violation -> !isTemporarilyAccepted(violation))
        .throwIfPresent();
```

`isTemporarilyAccepted(violation)` is an illustrative project-defined function. If you use filtering, document the reason, scope, and resolution deadline for architectural exceptions; otherwise, ignoring them can mask new violations.

Important lifecycle difference: `verify(options)` executes the checks unless verification has already been performed on that `ApplicationModules` instance. `detectViolations(options)` always executes the verifications. When you need to re-run with different options, create a new module model or use `detectViolations(options)` to ensure the rules are re-evaluated.

## 9. Organizing Architecture Tests in JUnit

A clean organization is to place custom rules in a dedicated method or class, then use the same options in the architecture test:

```java
import com.acme.shop.ShopApplication;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ModularityTests {

    @Test
    void verifiesModuleStructureAndLayering() {
        ArchRule domainMustNotDependOnWeb = noClasses()
                .that().resideInAPackage("com.acme.shop..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.acme.shop..web..");

        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(domainMustNotDependOnWeb);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

This test verifies both the module structure and the application's layering rule simultaneously. When a rule fails, ArchUnit's message helps identify which source class depends on which target class.

If there are multiple groups of rules, you can extract them into methods returning `ArchRule` or a factory creating `VerificationOptions`. Keep package names and scopes specific so rules do not accidentally apply to packages outside the application.

## 10. Common Errors

| Symptom | Cause | Solution |
|---|---|---|
| Custom rule runs but jMolecules rules disappear | Used `withAdditionalVerifications()` and accidentally replaced the default group | Use `andAdditionalVerifications()` if you want to append |
| Thinking `withoutAdditionalVerifications()` disables all checks | Confused additional rules with core module verification | Remember that cycles, API access, and `allowedDependencies` are still checked |
| jMolecules rules do not appear to run | jMolecules ArchUnit dependency is not on the classpath | Check the appropriate test/runtime dependency and `VerificationOptions.defaults()` |
| Rule matches too many packages | Used a broad pattern like `..domain..` in a multi-namespace application | Narrow the package identifier to the application root |
| Test does not re-run rules after changing options | Called `verify()` multiple times on the same already-verified instance | Create a new `ApplicationModules` or use `detectViolations(options)` |
| Custom rule is not applied | Created options but called `verify()` without passing options | Use `verify(options)` or `detectViolations(options)` |
| Architecture test ignores violations | Filtered violations too broadly or without a clear reason | Narrow the filter, document exceptions, and create a removal plan |

## 11. Key Takeaways

`VerificationOptions` allows customizing the additional verifications that run alongside module verification. Use `defaults().andAdditionalVerifications(rule)` to add ArchUnit rules to the default group; use `withAdditionalVerifications(rule)` to replace the default additional verification group; use `withoutAdditionalVerifications()` to disable the default group. Spring Modulith's core checks remain intact. You can run options with `ApplicationModules.verify(options)` or retrieve and filter results via `detectViolations(options)`. Define custom rules according to the application's specific architectural conventions and keep architecture tests in CI.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith 2.2.0 API – `VerificationOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [Spring Modulith 2.2.0 API – `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html)
- [jMolecules Architecture Rules](https://github.com/xmolecules/jmolecules)
