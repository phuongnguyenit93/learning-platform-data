# Reading Errors Caused by Additional Rules

In addition to core rules on the module graph, public APIs, and allowed dependencies, a project can add its own architecture rules. For example, a team might require modules to follow hexagonal architecture, restrict which packages may call other packages, or check the placement of domain components. These additional rules are usually expressed with ArchUnit and can be run alongside `ApplicationModules.verify()`.

When an additional rule fails, the error message typically states which rule was violated and which class or source member caused the violation. Reading that information properly helps determine whether the error lies in the application design, the scope applied by the rule, or the way the rule itself is written.

## 1. Distinguish core errors from additional rule errors

`ApplicationModules.verify()` checks Spring Modulith's core architecture rules, including:

- The module graph has no cycles.
- A module only accesses the public API of another module.
- Dependencies must be declared in `allowedDependencies` if the module uses an allow-list.

Additionally, Spring Modulith can run additional verifications configured in `VerificationOptions`. Some integrations, such as jMolecules ArchUnit when present on the classpath, can contribute additional rules. Projects can also register their own ArchUnit rules.

The two error groups carry different meanings. If an error belongs to a core rule, inspect module boundaries, API packages, and the dependency graph. If an error belongs to an additional rule, read the rule description and the condition it enforces. Do not modify `allowedDependencies` to fix a hexagonal architecture violation, and do not disable all verifications just because an additional rule reports an error.

## 2. An additional rule run alongside ApplicationModules

For instance, a team wants to verify hexagonal architecture with jMolecules. You can create the rule and pass it into `VerificationOptions`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ModularityTests {

    @Test
    void verifiesModulesAndHexagonalArchitecture() {
        var hexagonalRule = JMoleculesArchitectureRules.ensureHexagonal(
                VerificationDepth.STRICT
        );

        var options = VerificationOptions.defaults()
                .andAdditionalVerifications(hexagonalRule);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

This example requires the corresponding jMolecules ArchUnit dependency in the test runtime. `andAdditionalVerifications(…)` retains the default additional verifications and adds the hexagonal rule. If using `withAdditionalVerifications(…)`, the default additional verification group is replaced by the provided group. Spring Modulith's core rules are still executed.

A project can also write its own ArchUnit rule. The following example requires classes in `orders` not to depend directly on the implementation package `inventory.internal`:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

ArchRule ordersMustUseInventoryApi = noClasses()
        .that().resideInAPackage("..orders..")
        .should().dependOnClassesThat()
        .resideInAPackage("..inventory.internal..")
        .because("orders must use the public inventory API");
```

Register the rule in options:

```java
var options = VerificationOptions.defaults()
        .andAdditionalVerifications(ordersMustUseInventoryApi);

ApplicationModules.of(ShopApplication.class).verify(options);
```

The rule above adds a project-specific policy. It does not replace Spring Modulith's internal package checks; it helps explicitly express an architectural condition the team wants to enforce.

## 3. Reading the structure of a violation message

Messages from ArchUnit usually contain sections with the following meanings. Exact formatting can vary by version and rule type, so look for the equivalent parts:

| Component | What to look for | How to use |
|---|---|---|
| Rule description | Rule name or `should` clause | Know which architectural condition failed |
| Violation count | Total number of violations found | Estimate impact scope and identify recurring errors |
| Source class/member | Class, field, constructor, or method initiating the dependency | Identify where to start investigating |
| Target class/member | Type or member referenced by the source | Identify the inappropriate target package or class |
| Source location | File and line number if provided | Open the exact spot to inspect imports, signatures, or calls |
| Rule reason | Description content or `because(…)` | Understand why the team established the rule |

Illustrative example of a possible output:

```text
Architecture Violation
Rule: orders must use the public inventory API
Violations: 1

Source:
  com.acme.shop.orders.OrderService

Dependency:
  com.acme.shop.orders.OrderService
  -> com.acme.shop.inventory.internal.StockRepository

Reason:
  orders must use the public inventory API
```

This is a condensed example to illustrate how to read it, not a verbatim fixed ArchUnit output. From this information, we can conclude that `OrderService` creates a dependency on `StockRepository` in an internal package. The next step is inspecting constructor signatures, imports, and business flow to switch to the appropriate public API.

## 4. Tracing from the rule to the root cause in source code

When reading an additional rule error, investigate in order:

1. **Read the rule name and condition.** Identify which package, annotation, stereotype, layer, or dependency relationship the rule checks.
2. **Determine the input scope.** Check whether the rule applies to all application classes, a package, or a group of classes selected by a predicate.
3. **Find the source and target.** Identify the source class creating the dependency and the target class being referenced. Read both sides to understand the business meaning.
4. **Trace down to the specific relationship.** Inspect the import, field, constructor parameter, method parameter, return type, annotation, or method call causing the violation.
5. **Compare against architectural intent.** Determine whether the source code is wrong or the rule misstates the policy the team wants to enforce.
6. **Choose the smallest fix.** Fix the dependency, move the abstraction, change the package, or narrow the rule if the current scope is wrong.
7. **Re-run verification.** Confirm the fixed rule passes and Spring Modulith's core rules still execute.

Do not look only at the first import line. A dependency can appear via a generic type, return type, parameter type, annotation, or accessed member. Read the exact relationship pointed out by ArchUnit.

## 5. Example: error caused by a layer or hexagonal architecture rule

Suppose the team organizes source code into `domain`, `application`, and `infrastructure` layers. By design, domain must not depend on infrastructure. An additional rule can check this condition:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

ArchRule domainMustNotDependOnInfrastructure = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..");
```

If the message reports that `Order` in the domain package depends on `JpaOrderRepository` in infrastructure, revisit the abstraction. Domain can declare a repository port that it owns; the JPA adapter in infrastructure implements that port. Then domain code only depends on an abstraction belonging to domain.

```java
package com.acme.shop.orders.domain;

import java.util.Optional;
import java.util.UUID;

public interface OrderRepository {

    Optional<Order> findById(UUID id);
}
```

The adapter resides in infrastructure:

```java
package com.acme.shop.orders.infrastructure;

import java.util.Optional;
import java.util.UUID;

import com.acme.shop.orders.domain.Order;
import com.acme.shop.orders.domain.OrderRepository;
import org.springframework.stereotype.Repository;

@Repository
class JpaOrderRepository implements OrderRepository {

    @Override
    public Optional<Order> findById(UUID id) {
        // Use the Spring Data repository and convert the entity to the domain model.
        return Optional.empty();
    }
}
```

The adapter example only outlines where the implementation belongs; a real application must declare the Spring Data repository dependency and appropriate mapping. What matters is that domain does not import types or repository implementations belonging to infrastructure.

## 6. Distinguishing real errors from overly broad rules

Not every violation means the source code must change. A rule might accidentally apply to generated classes, configuration classes, or packages outside the scope the team wants to check. Before exempting anything, verify:

- Does the source class selector predicate match the right package and class kinds?
- Does the package pattern use `..`, causing the scope to match more broadly than intended?
- Does the rule inadvertently apply to generated code or test fixtures?
- Does an abstraction genuinely belong to another layer, or was it simply placed in the wrong package?
- Could the rule be expressed more clearly with annotations or a stable naming convention?

If a rule applies too broadly, fix the predicate or scope of the rule. If a technical class genuinely falls outside inspection, an intentional narrow exclusion can be added. Never add broad exclusions to hide violations caused by business code.

## 7. Handling multiple violations of the same rule

One rule can report multiple violating dependencies at once. For example, several services in `orders` all reference an internal repository of `inventory`. In that case, group violations by source package, target package, or relationship type:

| Violation group | Resolution |
|---|---|
| Multiple classes accessing the same internal repository | Design an appropriate API or Named Interface for consumers to use |
| Multiple domain classes depending on infrastructure frameworks | Move abstractions into domain and have adapters implement them |
| Only a group of generated classes flagged as errors | Check rule scope and configure a narrow exclusion if justified |
| Multiple packages violating the same convention | Fix using a consistent pattern, then re-run the rule |

Fixing in groups addresses shared root causes. However, keep the specific list of violations to ensure you do not overlook a dependency that has a different meaning from the rest.

## 8. When should you adjust the rule or VerificationOptions?

Adjust source code when the rule accurately describes the architecture and the dependency genuinely violates it. Adjust the rule when its matching condition or applied scope no longer reflects the team's intent. Only change the additional verification group when verification policy has changed for a clear reason.

Spring Modulith provides methods in `VerificationOptions` to manage additional verifications:

| Method | Effect | When to use |
|---|---|---|
| `andAdditionalVerifications(…)` | Keeps the existing additional group and adds rules | When extending architectural policy |
| `withAdditionalVerifications(…)` | Replaces the existing additional group with a new group | When wanting to replace the additional rule set |
| `withoutAdditionalVerifications()` | Disables the default additional verification group | When not wanting to run that additional group; core Modulith rules still run |

If you need to exempt a known violation during a transition period, you can use `detectViolations()` to retrieve the list, filter by specific conditions, and call `throwIfPresent()` on the remaining violations. Each exception should have an owner, a reason, and a removal deadline. Do not filter by generic message strings or discard all violations just to make CI green.

## 9. Error handling workflow in CI

When CI fails due to an additional rule, save the full log and follow these steps:

1. Identify the test calling `ApplicationModules.verify()` and the `VerificationOptions` in use.
2. Distinguish Spring Modulith core errors from errors coming from ArchUnit or additional integrations.
3. Read the rule description, source class, target class, and source code location.
4. Classify the error as a design violation, incorrect rule scope, or an approved exception.
5. Fix the code or rule according to the actual cause; document the reason clearly if a temporary exception is needed.
6. Re-run the architecture test and verify the log contains no unexpected violations.

Do not remove architecture tests from the pipeline merely because an additional rule reports errors. A good rule detects drift from the agreed architecture early; its logs provide the signal needed to fix designs or refine policies in a controlled manner.

## 10. Self-check exercise

For the rule `orders must use the public inventory API`, read the following cases:

| Dependency in source code | Result under the rule | How to handle |
|---|---|---|
| `OrderService` references `inventory.Inventory` in the API package | Valid | Keep dependency through public API |
| `OrderService` references `inventory.internal.StockRepository` | Violation | Use public API or an appropriate Named Interface |
| A generated class in package `orders.generated` is selected by the rule | Needs scope review | Adjust the predicate if generated code is outside policy |
| Domain directly calls `JpaOrderRepository` | Layer violation | Move repository port to domain and have adapter implement it |

Try adding an ArchUnit rule to `VerificationOptions`, intentionally introduce a violating dependency in an experimental branch, and run the architecture test. Read the rule description, source, target, and source location in the output. Then fix the dependency or rule scope, re-run the test, and confirm Spring Modulith's core rules are still verified.
