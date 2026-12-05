# Default Verification and Additional Verifications

Spring Modulith provides application module structure verification rules right inside `ApplicationModules.verify()`. When an application needs organization-specific rules or wants to adjust checks automatically enabled based on the classpath, you can pass `VerificationOptions` to `verify(options)` or `detectViolations(options)`.

The key distinction is between **Spring Modulith's core verification** and **additional verifications**. Core rules check module boundaries. Additional checks can come from jMolecules integration on the classpath or from project-defined `ArchRule`s.

## 1. What Does Core Verification Always Check?

When you call `ApplicationModules.of(ShopApplication.class).verify()`, Spring Modulith checks the main module structure rules:

| Core Rule | Meaning |
|---|---|
| No dependency cycles between modules | The module dependency graph must be a directed acyclic graph |
| Only access exposed API of other modules | Modules must not reference types in internal packages of a `CLOSED` module |
| Comply with `allowedDependencies` if declared | A module may only depend on the modules or named interfaces that have been allowed |

These rules belong to Spring Modulith's module verification process. `VerificationOptions` primarily adjusts the additional checks that run alongside that process; it is not a switch to disable core structural rules.

Basic verification example:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules.of(ShopApplication.class).verify();
```

If there are no violations, the call completes normally. If there are violations, `verify()` throws `Violations`.

## 2. Where Do Additional Verifications Come From?

Spring Modulith has an optional integration with the jMolecules ArchUnit libraries. If the appropriate jMolecules libraries appear on the classpath, the Domain-Driven Design and architectural verification rules provided by that integration are automatically executed alongside verification.

This means the same `verify()` call can run a different number of additional rules between two projects, depending on their dependencies. An application that does not use jMolecules still gets Spring Modulith's core module rules.

`VerificationOptions` has been available since Spring Modulith 1.4. `VerificationOptions.defaults()` creates the default options and includes the jMolecules checks if they are on the classpath:

```java
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults();
```

Normally you can call `verify()` with no arguments to use the default behavior. Creating options explicitly is useful when you want to add custom rules or control additional checks.

## 3. Registering a Custom ArchRule

Suppose the team's architecture requires that the `orders` module must not depend directly on the `infrastructure` package. You can express that rule using ArchUnit:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;

ArchRule ordersMustNotDependOnInfrastructure = noClasses()
        .that().resideInAPackage("..orders..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..infrastructure..");
```

Then append the rule to the default checks using `andAdditionalVerifications()`:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(ordersMustNotDependOnInfrastructure);

ApplicationModules.of(ShopApplication.class).verify(options);
```

`andAdditionalVerifications()` registers the new rule **on top of the default additional verifications**. If jMolecules is on the classpath, the checks from that integration are still kept alongside the project's rule.

You can pass multiple rules at once:

```java
VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                ordersMustNotDependOnInfrastructure,
                anotherArchitectureRule);
```

The `ArchRule`s are executed alongside Spring Modulith's core verification. If a rule fails, the violation is included in the combined result and `verify(options)` throws `Violations`.

## 4. Distinguishing andAdditionalVerifications and withAdditionalVerifications

The two methods have similar names but different behavior. This is the most common source of confusion when customizing options:

| Method | Behavior |
|---|---|
| `andAdditionalVerifications(...)` | Adds new rules alongside the default additional verifications |
| `withAdditionalVerifications(...)` | Sets the list of additional verifications to run and disables those registered by default |
| `withoutAdditionalVerifications()` | Disables the additional verifications registered by default |

If your goal is to **append** the team's rules while keeping the automatic jMolecules checks, use `andAdditionalVerifications()`.

If your intention is to replace the default additional rules with a project-managed rule set, use `withAdditionalVerifications()`:

```java
VerificationOptions options = VerificationOptions.defaults()
        .withAdditionalVerifications(ordersMustNotDependOnInfrastructure);
```

The call above does not mean "keep all default rules and add one rule." It replaces the additional verifications run by default with the passed-in rule. Spring Modulith's core rules regarding cycles, API/internal packages, and `allowedDependencies` are still executed.

## 5. When to Use withoutAdditionalVerifications?

`withoutAdditionalVerifications()` disables the additional verifications registered by default, such as the jMolecules rules automatically discovered from the classpath:

```java
VerificationOptions options = VerificationOptions.defaults()
        .withoutAdditionalVerifications();

ApplicationModules.of(ShopApplication.class).verify(options);
```

After this configuration, Spring Modulith still verifies the core module structure: dependency cycles, internal package access, and allowlists if present. Only the default additional check group is disabled.

This is a broad-impact choice. If the project relies on jMolecules to verify DDD conventions, disabling additional verifications skips those checks. Only use it when you understand which rules are removed and have an appropriate alternative verification plan.

## 6. Choosing Options by Goal

| Goal | Recommended Configuration |
|---|---|
| Use all default behavior | `ApplicationModules.of(...).verify()` |
| Create default options for further configuration | `VerificationOptions.defaults()` |
| Add custom rules and keep default rules | `defaults().andAdditionalVerifications(rule)` |
| Run only a project-specified set of additional rules | `defaults().withAdditionalVerifications(rule)` |
| Disable default additional verifications | `defaults().withoutAdditionalVerifications()` |
| Retrieve the list of violations with specific options | `modules.detectViolations(options)` |

A practical rule of thumb is to start with the default options, then change them only when there is a specific architectural requirement. Do not disable all additional verifications just because one third-party rule produces an error; identify the exact failing rule and decide whether you need to adjust the model or replace that rule specifically.

## 7. Diagnosing with detectViolations(options)

`verify(options)` throws an exception when violations exist. If you want to inspect the result before deciding to throw, use `detectViolations(options)`:

```java
var violations = ApplicationModules.of(ShopApplication.class)
        .detectViolations(options);

if (violations.hasViolations()) {
    violations.getMessages().forEach(System.err::println);
    violations.throwIfPresent();
}
```

`detectViolations(options)` runs the verifications according to the passed options and returns `Violations`. You can read the messages, filter violations already handled under an explicit policy, or call `throwIfPresent()` to fail the test.

Unlike `verify(options)`, which only runs if verification has not yet been performed on that `ApplicationModules` instance, `detectViolations(options)` always re-executes the checks. When testing multiple option sets on the same instance, use `detectViolations(options)` to avoid relying on previously cached verification results.

## 8. Putting Custom Verification into an Architecture Test

You can group rule creation and verification execution into a dedicated test:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ModuleArchitectureTests {

    private static final ArchRule ORDERS_AVOID_INFRASTRUCTURE = noClasses()
            .that().resideInAPackage("..orders..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..infrastructure..");

    @Test
    void verifiesModuleStructureAndTeamRules() {
        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(ORDERS_AVOID_INFRASTRUCTURE);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

The example uses the ArchUnit API, so the project needs ArchUnit on the test compile classpath. Spring Modulith uses ArchUnit for code analysis and `ArchRule`s; check your project version's dependency management if the imports cannot be resolved.

When a custom rule fails, read the `Violations` message to identify the source class, target class, and rule description. Then decide whether to change the code or update the rule if the architectural scope has intentionally changed. Avoid writing overly broad rules that forbid valid dependencies or verbatim duplicate core rules that Spring Modulith already checks.

## 9. Common Misconceptions

- **Thinking `VerificationOptions` toggles all module verification:** options adjust additional verifications; core module structure rules still run.
- **Using `withAdditionalVerifications()` to append:** this method replaces the default additional verifications. Use `andAdditionalVerifications()` to append.
- **Thinking `defaults()` always runs jMolecules:** built-in rules are only included when the appropriate jMolecules libraries are on the classpath.
- **Thinking `withoutAdditionalVerifications()` disables cycle or API/internal checks:** the method only disables the default registered additional checks group.
- **Thinking a custom `ArchRule` replaces `allowedDependencies`:** custom rules and module dependency rules address different requirements; both can run together.
- **Calling `verify(options)` multiple times to test different options on the same instance:** `verify()` does not re-run if already verified; use a new instance or `detectViolations(options)` when re-execution is needed.
- **Assuming a custom rule automatically understands module boundaries:** an ArchUnit rule must describe the packages/types the team wants to control; write clear predicates and inspect violation messages.

## 10. VerificationOptions Configuration Checklist

- [ ] Identified whether the requirement belongs to core module rules or additional verifications.
- [ ] Checked whether jMolecules is on the classpath and which rules run automatically.
- [ ] Selected `andAdditionalVerifications()` or `withAdditionalVerifications()` appropriately according to the goal.
- [ ] Only used `withoutAdditionalVerifications()` when dropping default additional rules is acceptable.
- [ ] Custom `ArchRule` clearly describes source and target packages/types.
- [ ] Ran `verify(options)` in an architecture test.
- [ ] Used `detectViolations(options)` when re-running or diagnosing multiple option sets.
- [ ] Read and addressed `Violations` messages instead of ignoring errors just to make tests green.

`VerificationOptions` allows tuning the level of architectural checking to project needs. Clearly understanding the boundary between core module rules, automatic classpath rules, and custom ArchUnit rules helps the team extend verification without accidentally dropping checks that protect modules.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [VerificationOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html)
