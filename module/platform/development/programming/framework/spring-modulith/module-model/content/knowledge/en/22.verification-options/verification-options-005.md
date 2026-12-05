# jMolecules Architecture Rules in Options

Spring Modulith's `ApplicationModules.verify()` checks the foundational rules of a modular monolith: dependencies between modules do not form cycles, modules only access exposed APIs, and dependencies must be in `allowedDependencies` if the module declares an allowlist.

In a project, the team may want to verify an additional architectural style at the class and package level. For example, domain must not depend on infrastructure, application services only call ports, or adapters must sit on the outside of hexagonal architecture. jMolecules provides annotations describing architectural roles and ArchUnit rules to check those relationships. Spring Modulith connects these rules to `verify()` via `VerificationOptions`.

## 1. Spring Modulith Verification vs. jMolecules Verification

The two check groups address two different scopes:

| Group | What Does It Check? | Examples |
| --- | --- | --- |
| Spring Modulith module verification | Relationships between application modules | No module dependency cycles; no internal package access; comply with `allowedDependencies` |
| jMolecules architecture verification | Relationships between types, layers, ports, adapters, aggregates, and architectural building blocks | Domain does not depend on infrastructure; adapters do not call back into application in forbidden directions; aggregates follow DDD rules |

For example, Spring Modulith can confirm that `order` only depends on `inventory` and `customer`. That does not prove a class in `order.domain` does not directly call a JDBC adapter. Module rules check boundaries between modules; jMolecules rules can check the structure inside modules according to a specific architectural style.

`VerificationOptions` is the configuration object for the additional verifications executed alongside module verification. It does not replace the module model, create dependencies, or alter `allowedDependencies`.

## 2. jMolecules ArchUnit Is Integrated When Present on the Classpath

jMolecules provides annotations and abstractions to represent building blocks such as aggregates, entities, repositories, domain events, ports, adapters, and layers. The `jmolecules-archunit` module provides ArchUnit rules to verify the architectural relationships described by those stereotypes.

Spring Modulith can integrate with jMolecules ArchUnit. When the appropriate jMolecules dependencies are present on the classpath, `VerificationOptions.defaults()` includes the built-in DDD verifications in the default configuration. Consequently, the result of `ApplicationModules.verify()` can include both module boundary violations and violations of the corresponding DDD rules.

Having jMolecules on the classpath does not mean every preset such as Hexagonal, Onion, or Layered is automatically selected. The default integration does not decide on its own which architectural style the project wants to apply. Specific architecture presets must be chosen by the team and registered explicitly. `VerificationOptions` is where those rules are combined with default verification.

## 3. Preparing jMolecules Dependencies

If you want to use jMolecules rules, add the ArchUnit integration and the corresponding annotation artifacts to the architecture test's classpath. For example, with Gradle:

```kotlin
dependencies {
    testImplementation("org.jmolecules.integrations:jmolecules-archunit")
    testImplementation("org.jmolecules:jmolecules-ddd")
    testImplementation("org.jmolecules:jmolecules-hexagonal-architecture")
}
```

The required annotation artifacts depend on the rules the project uses. If you only use DDD rules, you need the corresponding DDD types; if you use Hexagonal stereotypes, you need the artifact containing the Hexagonal annotations. Manage versions using the jMolecules BOM and select a version compatible with your project's Spring Modulith, ArchUnit, and Java versions.

With Maven, declare the corresponding artifacts in `dependencies` and use the BOM to manage versions. If verification is only run in tests, you can put them in test scope. If a runtime component of the application also invokes verification, the required artifacts must be present on the runtime classpath.

Some rules may directly reference annotation types upon initialization. Therefore, adding only `jmolecules-archunit` without the annotation artifacts needed by the rule can lead to `NoClassDefFoundError`. Check the dependency tree and make sure related artifacts are aligned.

## 4. `VerificationOptions.defaults()`

Create default options:

```java
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults();
```

`defaults()` creates a `VerificationOptions` containing the default additional verifications, including jMolecules verifications if they are present and detected on the classpath. If the classpath does not have the appropriate jMolecules integration, Spring Modulith still runs its core module rules.

Normally, when no customization is needed, all you need is:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

The overload without options uses the default configuration. Use `VerificationOptions` when you need to replace or add specific ArchUnit rules.

## 5. Adding an Architecture Rule to Verification

Suppose the team wants to verify a Hexagonal Architecture structure. jMolecules provides a rule preset via `JMoleculesArchitectureRules.ensureHexagonal()`:

```java
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal();

var options = VerificationOptions.defaults()
        .andAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(options);
```

`ensureHexagonal()` returns an ArchUnit `ArchRule`. `andAdditionalVerifications(…)` registers this rule alongside the existing additional verifications in the default options. This is usually the right approach when you want to keep the default jMolecules DDD checks and add another architectural rule.

Then, `verify(options)` runs both Spring Modulith's module rules and the additional verifications selected by the options. If a rule detects a violation, the architecture test fails.

## 6. Distinguishing `withAdditionalVerifications()` and `andAdditionalVerifications()`

The two methods have similar names but different semantics. This is an important point to pay attention to when combining jMolecules with Spring Modulith:

| Method | Behavior |
| --- | --- |
| `withAdditionalVerifications(rules…)` | Redefines the set of additional verifications to run; default additional verifications are replaced |
| `andAdditionalVerifications(rules…)` | Adds rules to the existing additional verifications set, keeping the default rules |
| `withoutAdditionalVerifications()` | Disables the additional verifications registered by default |

For example, to run the Hexagonal rule alongside the default additional verifications:

```java
var options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                JMoleculesArchitectureRules.ensureHexagonal()
        );
```

If you use `withAdditionalVerifications()`:

```java
var options = VerificationOptions.defaults()
        .withAdditionalVerifications(
                JMoleculesArchitectureRules.ensureHexagonal()
        );
```

the default additional verification set is replaced with the passed-in Hexagonal rule. Spring Modulith's core module checks are still performed; what gets replaced is the additional verification set, such as the jMolecules checks registered by default.

Choose `andAdditionalVerifications()` when the goal is to extend. Choose `withAdditionalVerifications()` when intentionally replacing the default additional rule set with a project-controlled set.

## 7. When Is `withoutAdditionalVerifications()` Used?

You can disable the default additional verifications:

```java
var options = VerificationOptions.defaults()
        .withoutAdditionalVerifications();

ApplicationModules.of(ShopApplication.class).verify(options);
```

Core module checks such as module cycles, package boundaries, and `allowedDependencies` are still performed. This method only disables the additional verifications registered by default.

Some reasons you might need to disable them:

- The project does not yet use jMolecules stereotypes, but the integration dependency is transitively present.
- The team is incrementally migrating a codebase and wants to temporarily separate DDD errors from module boundary errors.
- You want to register a custom set of `ArchRule`s yourself and explicitly manage which rules are executed.

Do not disable verification just to make tests green. If a default rule reports an error, determine whether the error reflects a real violation or an incomplete annotation model. If disabled temporarily, clearly document the reason and the condition for re-enabling it in the architecture test.

## 8. Commonly Used jMolecules Architecture Presets

`JMoleculesArchitectureRules` provides several presets that can be registered in `VerificationOptions`:

| Rule | Goal | Commonly Used Annotations/Stereotypes |
| --- | --- | --- |
| `ensureHexagonal()` | Checks relationships between application, ports, and adapters under Hexagonal Architecture | `@Application`, `@Port`, `@PrimaryPort`, `@SecondaryPort`, `@Adapter`, `@PrimaryAdapter`, `@SecondaryAdapter` |
| `ensureLayering()` | Checks dependency ordering between interface, application, domain, and infrastructure layers | `@InterfaceLayer`, `@ApplicationLayer`, `@DomainLayer`, `@InfrastructureLayer` |
| `ensureLayeringStrict()` | Applies stricter layering rules, allowing access only to the next layer in the defined direction | Corresponding layer annotations |
| `ensureOnionSimple()` | Checks the basic rings of Onion Architecture | `@DomainRing`, `@ApplicationRing`, `@InfrastructureRing` |
| `ensureOnionClassical()` | Checks rings under the classical Onion variant | `@DomainModelRing`, `@DomainServiceRing`, `@ApplicationServiceRing`, `@InfrastructureRing` |

These presets are architectural choices, not a rule set that must all be enabled simultaneously. A project can choose Hexagonal or Onion depending on how the code is organized. Enabling multiple presets with different assumptions on the same codebase can cause rules to overlap or impose requirements that do not fit the actual design.

## 9. Example: Adding a Hexagonal Rule While Keeping Default Verifications

Suppose the `order` module is organized using ports and adapters:

```text
order
├── application
│   └── PlaceOrderService.java
├── domain
│   └── Order.java
├── port
│   ├── PlaceOrderUseCase.java
│   └── InventoryPort.java
└── adapter
    ├── web
    │   └── OrderController.java
    └── persistence
        └── JpaOrderAdapter.java
```

The types can be marked with the corresponding jMolecules stereotypes. Then, register the Hexagonal rule in the test:

```java
package com.acme.shop;

import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ArchitectureTests {

    @Test
    void verifiesModulesAndHexagonalArchitecture() {
        var options = VerificationOptions.defaults()
                .andAdditionalVerifications(
                        JMoleculesArchitectureRules.ensureHexagonal()
                );

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

This test checks two levels: Spring Modulith verifies module dependencies and package boundaries; jMolecules checks references between application, ports, and adapters according to Hexagonal stereotypes. If an adapter is called directly from the domain or a layer references in the wrong direction, the ArchUnit rule can report a violation.

## 10. Adding Layered or Onion Rules

If the codebase uses a layered architecture, you can register a layering rule:

```java
var options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                JMoleculesArchitectureRules.ensureLayeringStrict()
        );

ApplicationModules.of(ShopApplication.class).verify(options);
```

For Onion Architecture:

```java
var options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                JMoleculesArchitectureRules.ensureOnionSimple()
        );

ApplicationModules.of(ShopApplication.class).verify(options);
```

Or choose the classical Onion variant with `ensureOnionClassical()`. Use the exact group of stereotypes recognized by the corresponding rule. If classes are not annotated with layer/ring annotations, the rule may fail to classify them into the expected groups or report non-compliant relationships.

## 11. Adding Custom ArchUnit Rules

It is not mandatory to use jMolecules presets. `VerificationOptions` accepts `ArchRule`, so a team can add custom ArchUnit rules for organizational conventions.

For example, the domain package must not depend on the web package:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

ArchRule domainMustNotDependOnWeb = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..web..");

var options = VerificationOptions.defaults()
        .andAdditionalVerifications(domainMustNotDependOnWeb);

ApplicationModules.of(ShopApplication.class).verify(options);
```

Custom rules can be stored as constants or factory methods so multiple tests can share them. Name rules after the architectural intent and write clear descriptions so diagnostics are meaningful when CI fails.

## 12. Using Options with `detectViolations()`

`verify(options)` throws an exception if there are violations. If you want to retrieve the violation set to filter, log, or process according to custom policy, you can use `detectViolations(options)`:

```java
var options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                JMoleculesArchitectureRules.ensureHexagonal()
        );

var violations = ApplicationModules.of(ShopApplication.class)
        .detectViolations(options);

violations.throwIfPresent();
```

`detectViolations(options)` runs the same selected check set and returns `Violations`. The team can inspect or filter violations before calling `throwIfPresent()`. You should only ignore a violation when there is a specific architectural reason, a narrow scope, and a remediation plan; do not filter violations in bulk to hide issues.

## 13. Distinguishing `VerificationOptions` from Module Configurations

`VerificationOptions` is configuration at the moment the verification API is called. It differs from application module metadata:

| Mechanism | Role |
| --- | --- |
| `@ApplicationModule(allowedDependencies = …)` | Restricts which modules/interfaces a module is allowed to depend on |
| `@NamedInterface` | Exposes a sub-package as a named API |
| `@ApplicationModule(type = OPEN)` | Relaxes protection of a module's internal packages |
| `VerificationOptions` | Selects additional verifications to run alongside module verification |
| jMolecules `ArchRule` | Describes class/package-level architectural rules such as Hexagonal, Layered, or Onion |

Changing `VerificationOptions` does not modify the module model and does not make a dependency valid under `allowedDependencies`. It only changes the set of rules run during that verification pass.

## 14. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| Having `jmolecules-archunit` automatically runs every architecture preset. | Default jMolecules verifications are integrated when appropriate on the classpath; Hexagonal, Layered, or Onion presets must be selected explicitly. |
| `VerificationOptions.defaults()` only contains Spring Modulith rules. | It can include jMolecules verifications if the corresponding dependencies are present. |
| `withAdditionalVerifications()` always adds rules without affecting old rules. | This method replaces the default additional verification set; use `andAdditionalVerifications()` to append. |
| `withoutAdditionalVerifications()` disables all of `ApplicationModules.verify()`. | It only disables default additional verifications; core module checks still run. |
| Adding an ArchRule changes `allowedDependencies`. | ArchRules check type/package relationships; the module allowlist remains separate metadata. |
| Selecting Hexagonal and Onion together is always better. | Only select rules matching the architecture the codebase actually applies; overlapping rules can create conflicting requirements. |
| Only `jmolecules-archunit` is needed, no annotation artifacts required. | Rules may require the corresponding annotation types on the classpath; missing them can cause class-loading errors or prevent stereotype classification. |

## 15. Key Takeaways

`VerificationOptions` allows customizing additional verifications run alongside `ApplicationModules.verify()` or `detectViolations()`. `defaults()` keeps the default additional configuration and integrates jMolecules verifications when the corresponding dependencies are present. `andAdditionalVerifications()` adds new rules while keeping default rules; `withAdditionalVerifications()` replaces the additional rule set; `withoutAdditionalVerifications()` disables the default additional set.

jMolecules provides ArchUnit rules for DDD, Hexagonal, Layered, and Onion Architecture. Choose the preset matching the stereotypes used by the codebase, register it with `VerificationOptions`, and run verification in tests/CI. Do not confuse class/layer-level rules with Spring Modulith's module rules: they complement each other. Finally, manage jMolecules dependencies and annotation artifacts properly on the classpath so rules can initialize and execute reliably.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `VerificationOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [jMolecules ArchUnit — `JMoleculesArchitectureRules`](https://javadoc.io/doc/org.jmolecules.integrations/jmolecules-archunit/latest/org/jmolecules/archunit/JMoleculesArchitectureRules.html)
- [jMolecules — Architecture and DDD Building Blocks](https://github.com/xmolecules/jmolecules)
