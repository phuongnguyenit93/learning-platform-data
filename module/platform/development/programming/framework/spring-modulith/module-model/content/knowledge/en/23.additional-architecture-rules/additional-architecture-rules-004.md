# Distinguishing Modulith Rules from jMolecules Rules

Spring Modulith and jMolecules can both verify the architecture of a Java application, but they focus on different questions. **Spring Modulith rules verify boundaries between application modules**; **jMolecules DDD rules verify how building blocks are modeled within a domain**; and **jMolecules architecture rules verify dependency directions between layers, rings, or ports/adapters**.

The three rule groups can complement each other in the same test. However, they should not be treated as the same verification suite, nor should one assume Spring Modulith automatically runs every rule that jMolecules provides.

## 1. Three distinct verification scopes

Suppose an e-commerce application has application modules `orders`, `catalog`, and `inventory`. Inside each module, code is further divided into domain, application, and infrastructure.

```text
com.example.shop
├── orders
│   ├── Order.java
│   ├── application
│   └── infrastructure
├── catalog
│   ├── Product.java
│   └── infrastructure
└── inventory
    ├── Stock.java
    └── infrastructure
```

We can ask questions at three levels:

| Rule group | Main question | Scope |
|---|---|---|
| Spring Modulith | Which module may depend on which module? Do consumers access internal packages? Are there module cycles? | Application modules and package boundaries |
| jMolecules DDD | Do aggregates, entities, identities, associations, and value objects follow the declared DDD relationships? | Domain model and relationships between building blocks |
| jMolecules Architecture | Do domain, application, infrastructure, or ports/adapters depend in the right direction? | Layers, onion rings, or hexagonal roles |

For example, `orders` importing `catalog.internal.ProductRepository` is a Spring Modulith boundary issue. `Order` holding a direct reference to another `Customer` aggregate is a DDD modeling issue. A domain class depending on a database adapter is a dependency direction issue in layered/onion/hexagonal architecture.

## 2. Spring Modulith verifies application module boundaries

`ApplicationModules.verify()` verifies the module model discovered from the application's packages. Core rules include:

1. **No module-level cycles:** dependencies between application modules must form a directed acyclic graph (DAG).
2. **Accessing other modules via API:** a module must not reference types inside internal sub-packages of a closed module. The base package is the default API; named interfaces can selectively expose a sub-package.
3. **Adhering to the allow-list when declared:** when a module specifies `allowedDependencies`, actual dependencies must be within the list of permitted modules or named interfaces.

For example, `orders` is only permitted to use the query API of `catalog`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::query"
)
package com.example.shop.orders;
```

If `orders` imports a type in `catalog.internal`, verification can report an error because the consumer is accessing internal implementation details. If `orders` creates a dependency on a module not in the allow-list, verification also reports a violation. If `orders` and `catalog` depend on each other, DAG checking detects a cycle.

These are rules about **module arrangement and inter-module dependencies**. They do not check whether an aggregate has an identity or whether a value object references another entity.

## 3. jMolecules DDD rules verify the domain model

jMolecules provides annotations and types to express DDD concepts such as `@AggregateRoot`, `@Entity`, `@ValueObject`, `@Identity`, `Association`, `Identifier`, and `Repository`. This metadata enables tools to analyze relationships in the domain model.

`JMoleculesDddRules.all()` is the ArchUnit rule suite for DDD constraints. Typical violations include:

- An entity or aggregate root lacks an identity declaration.
- An entity declares an incorrect owning aggregate root.
- An aggregate root or entity directly references another aggregate root instead of using an identifier or `Association`.
- A value object or identifier references an identifiable/entity, leaking identity relationships into a data type meant to represent values.

For example, the following model has a direct reference between two aggregates:

```java
@AggregateRoot
class Order {

    @Identity
    private OrderId id;

    // Should not hold another aggregate directly.
    private Customer customer;
}
```

The relationship can be expressed using an identifier or `Association`:

```java
@AggregateRoot
class Order {

    @Identity
    private OrderId id;

    private Association<Customer, CustomerId> customer;
}
```

With the type-based model, jMolecules also expresses aggregate ownership and identifiers in generic types:

```java
class Order implements AggregateRoot<Order, OrderId> {
    // Aggregate root with its own identifier.
}

class OrderLine implements Entity<Order, OrderLineId> {
    // Entity declaring the aggregate root it belongs to.
}
```

These rules help the domain model preserve consistency boundaries and avoid direct object graph links between aggregates. They do not replace Spring Modulith rules governing which modules are allowed to import packages from other modules.

## 4. jMolecules Architecture rules verify layering, onion, and hexagonal

In addition to DDD building block rules, jMolecules provides dedicated architectural rules in `JMoleculesArchitectureRules`. These rules use stereotypes/annotations to identify class roles and check dependency directions.

### Layered architecture

For layered architecture, jMolecules provides stereotypes such as:

- `@InterfaceLayer`
- `@ApplicationLayer`
- `@DomainLayer`
- `@InfrastructureLayer`

`JMoleculesArchitectureRules.ensureLayering()` checks dependencies according to the declared layer order. The `ensureLayeringStrict()` variant enforces stricter dependency directions, allowing access only to the immediately adjacent layer in the chain.

For example, if the domain layer depends directly on a controller or an infrastructure adapter, the layering rule can report an error depending on how the classes are annotated.

### Onion architecture

For onion architecture, rings are typically represented with `@DomainRing`, `@ApplicationRing`, and `@InfrastructureRing` (or the corresponding classical onion stereotypes). `ensureOnionSimple()` and `ensureOnionClassical()` verify dependency rules between rings and architectural unit boundaries.

The onion model directs dependencies from outer rings toward the core: infrastructure may depend on application, and application may depend on domain; domain should not depend back on infrastructure.

### Hexagonal architecture

For hexagonal architecture, jMolecules provides stereotypes such as `@Application`, `@Port`, `@PrimaryPort`, `@SecondaryPort`, `@Adapter`, `@PrimaryAdapter`, and `@SecondaryAdapter`. `ensureHexagonal()` checks how application, port, and adapter reference one another, including exposure/referrer rules between marked hexagons.

These rules answer questions about **the internal structure of a module or architectural unit**. Spring Modulith cannot infer on its own whether a project intends to follow layered, onion, or hexagonal architecture solely from module packages, so those rules must be selected and registered explicitly.

## 5. What does Spring Modulith automatically integrate from jMolecules?

Spring Modulith has an optional integration with the `jmolecules-archunit` library. When the appropriate library is present on the classpath, `VerificationOptions.defaults()` includes jMolecules' **DDD verification rules** in the default additional verifications group.

Key point to remember: this default integration does not mean Spring Modulith automatically runs every method of `JMoleculesArchitectureRules`. Rules such as `ensureLayering()`, `ensureOnionSimple()`, or `ensureHexagonal()` are specific architectural choices of the project and must be registered separately.

This can be summarized as:

| Rule | Run by `ApplicationModules.verify()` by default? | How to enable |
|---|---|---|
| Acyclic module graph | Yes | Core Spring Modulith rule |
| No access to internal packages of closed modules | Yes | Core Spring Modulith rule |
| `allowedDependencies` | Yes, if the module declares an allow-list | `@ApplicationModule(allowedDependencies = …)` |
| jMolecules DDD rules | Yes, if `jmolecules-archunit` integration is present and detected on the classpath | `VerificationOptions.defaults()` |
| jMolecules layered rules | Not automatic | Register `JMoleculesArchitectureRules.ensureLayering()` or the strict variant |
| jMolecules onion rules | Not automatic | Register `ensureOnionSimple()` or `ensureOnionClassical()` |
| jMolecules hexagonal rules | Not automatic | Register `ensureHexagonal()` |

Therefore, a project using `@DomainLayer` or `@Hexagon` should not assume that merely calling `ApplicationModules.verify()` already verifies layer/port/adapter relationships. Add the corresponding architectural rule to `VerificationOptions`.

## 6. Combining Modulith and jMolecules rules in a single check

Suppose a project wants to check Spring Modulith module boundaries while also enforcing onion architecture. We can add the onion rule to the default verifications:

```java
package com.example.shop;

import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ArchitectureTests {

    @Test
    void verifiesModulesAndOnionArchitecture() {
        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(
                        JMoleculesArchitectureRules.ensureOnionSimple());

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

The result includes:

- Spring Modulith module rules: DAG, API/internal packages, and allow-lists.
- Default jMolecules DDD rules if the integration is present on the classpath.
- The onion architecture rule explicitly registered by the project.

If the project follows layered architecture, you can replace `ensureOnionSimple()` with `ensureLayering()` or `ensureLayeringStrict()`. If following hexagonal architecture, use `ensureHexagonal()` and declare the appropriate port/adapter stereotypes. Only choose rules reflecting the architecture the team genuinely wants to maintain; there is no need to simultaneously enable architectural styles with conflicting rules.

## 7. Be careful with andAdditionalVerifications and withAdditionalVerifications

These two methods directly affect the default jMolecules rules:

```java
VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                JMoleculesArchitectureRules.ensureLayering());
```

`andAdditionalVerifications(...)` appends new rules on top of the default additional verifications. This is the right approach if you want to retain the DDD rules integrated by Spring Modulith and add layered/onion/hexagonal rules.

Conversely:

```java
VerificationOptions options = VerificationOptions.defaults()
        .withAdditionalVerifications(
                JMoleculesArchitectureRules.ensureLayering());
```

`withAdditionalVerifications(...)` replaces the default additional verification set with the passed-in rule. If jMolecules DDD rules were being automatically included from the classpath, this approach can prevent them from running during that verification.

If you only want to turn off the default additional verification group, `withoutAdditionalVerifications()` does that; core Spring Modulith rules are still executed. Do not use this method if your goal is to skip module cycle or internal package checks, because it does not disable those core rules.

## 8. Required dependencies and classpath scope

For Spring Modulith to integrate jMolecules DDD rules, `jmolecules-archunit` needs to be on the test classpath. When using DDD rules, ensure the corresponding DDD annotations/types such as `jmolecules-ddd` are also present. Architecture artifacts such as layered, onion, or hexagonal must be added accordingly if the project uses rules for that architectural style.

Gradle example for a test suite using DDD and onion:

```kotlin
dependencies {
    testImplementation("org.jmolecules.integrations:jmolecules-archunit")
    testImplementation("org.jmolecules:jmolecules-ddd")
    testImplementation("org.jmolecules:jmolecules-onion-architecture")
}
```

Manage versions through a compatible Spring Modulith/jMolecules BOM or existing dependency management. Do not add artifacts just to make tests pass if the project does not use the corresponding annotations and model.

If rules do not appear as expected, check the test runtime classpath, the `jmolecules-archunit` version, the artifacts containing DDD/architecture annotations, and how `VerificationOptions` is constructed. Annotations in source code without the ArchUnit integration library will not automatically trigger verification.

## 9. Example: one bug, two perspectives

Suppose `orders` uses `catalog.ProductCatalog` in the public API and complies with the allow-list. However, in the domain model, `Order` directly holds a reference to the `Customer` aggregate.

The outcome could be:

| Check | Result | Reason |
|---|---|---|
| Spring Modulith module boundary | PASS | `orders` accesses a valid API of a permitted module |
| jMolecules DDD | FAIL | `Order` directly references another aggregate instead of an identifier/`Association` |
| jMolecules layered/onion | Depends on structure | Depends on layer/ring stereotypes and actual dependency directions |

The reverse can also happen. The domain model complies with DDD rules, yet the `orders` module imports `catalog.internal.ProductRepository`. jMolecules DDD may not detect that violation, while Spring Modulith reports an internal package access error.

This is why rule groups must be combined according to goals: no single rule set replaces the remaining scopes.

## 10. How to read and handle violations

When verification fails, identify which rule detected the issue before modifying code:

| Violation symptom | Rule group to inspect | Resolution |
|---|---|---|
| Dependency cycle between `orders` and `inventory` | Spring Modulith | Break the cycle; review use case ownership and event/call directions |
| Importing `catalog.internal.*` | Spring Modulith | Use base package API or an exposed named interface |
| Dependency on a module not in the allow-list | Spring Modulith | Adjust dependency direction or intentionally declare the needed allowance |
| Aggregate missing identity | jMolecules DDD | Declare identity properly according to the domain model |
| Aggregate directly references another aggregate | jMolecules DDD | Use an identifier or `Association` |
| Domain layer depends on infrastructure | jMolecules layered/onion | Invert dependency direction via port/interface or move responsibility to the right layer |
| Primary/secondary adapter used in the wrong role | jMolecules hexagonal | Fix stereotypes and port/adapter relationships according to the use case |

If using `ApplicationModules.detectViolations(options)`, you can retrieve violation results for analysis before calling `throwIfPresent()`. However, filtering out violations should only be used when there is a clear reason and exception scope; it does not fix the architectural root cause.

## 11. Workflow for choosing rules for a project

1. Define business boundaries and packages for application modules.
2. Use `ApplicationModules.verify()` to protect the DAG, API/internal packages, and allow-lists.
3. If the domain uses jMolecules, add `jmolecules-archunit` along with the required DDD artifacts to run default DDD rules.
4. Choose the internal architectural style for modules: layered, onion, or hexagonal.
5. Register the corresponding rule using `andAdditionalVerifications(...)` to preserve default additional checks.
6. Only use `withAdditionalVerifications(...)` when intentionally replacing the entire default additional verification group.
7. Read violations according to the appropriate rule group and fix boundaries, the domain model, or dependency directions where responsibility belongs.

Spring Modulith protects how modules collaborate with one another. jMolecules DDD keeps the domain model consistent, while jMolecules Architecture rules protect the layer/ring/port-adapter structure the team has chosen. Properly combining these three scopes verifies architecture from modular monolith boundaries down to the internal structure of each module.

References: [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html), [VerificationOptions Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html), [Issue clarifying Spring Modulith's jMolecules DDD integration scope](https://github.com/spring-projects/spring-modulith/issues/228), [jMolecules README](https://github.com/xmolecules/jmolecules), [JMoleculesArchitectureRules source](https://github.com/xmolecules/jmolecules-integrations/blob/main/jmolecules-archunit/src/main/java/org/jmolecules/archunit/JMoleculesArchitectureRules.java).
