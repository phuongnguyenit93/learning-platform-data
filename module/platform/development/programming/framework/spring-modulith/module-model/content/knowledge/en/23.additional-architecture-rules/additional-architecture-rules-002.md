# DDD Architecture Rules When Libraries Are on the Classpath

Spring Modulith does not only check boundaries between application modules. When the jMolecules ArchUnit library and the corresponding DDD model are present on the classpath, calls to `ApplicationModules.verify()` or `detectViolations()` also automatically execute jMolecules' DDD rule set.

This allows the team to verify another architectural layer: whether entities, aggregate roots, value objects, and associations adhere to the relationships declared by the DDD model. Activation is classpath-based, so a module test can begin checking additional DDD rules once the team adds the dependencies. This lesson explains the activation conditions, the rule groups applied, how to interpret errors, and how to add layering, onion, or hexagonal rules when the project needs them.

## Objectives

After this lesson, you will be able to:

- Distinguish Spring Modulith's default module rules from the DDD rules added by jMolecules.
- Identify the dependencies required to enable automatic DDD verification.
- Explain rules regarding identity, entity ownership, references between aggregates, and value objects.
- Use jMolecules' annotation-based or type-based model to describe a domain model.
- Diagnose errors when DDD or ArchUnit dependencies are missing from the classpath.
- Add hexagonal, layered, or onion rules using `VerificationOptions`.
- Integrate architecture verification into tests and CI to detect violations early.

## Two rule groups running in a single verification

Spring Modulith always checks application module structure according to its model. Core rules include:

- The dependency graph between modules has no cycles.
- Other modules may only reference types located in exposed API packages; access to internal packages is rejected unless the module is open.
- If a module declares `allowedDependencies`, dependencies must adhere to that list.

These rules protect package and module boundaries. They do not automatically verify that an aggregate has an identity, that an entity belongs to the right aggregate root, or that a value object avoids referencing entities.

When jMolecules ArchUnit is on the classpath, Spring Modulith additionally integrates jMolecules' DDD verification suite. Therefore, a single call:

```java
ApplicationModules.of(Application.class).verify();
```

can perform both groups of checks. If the corresponding integration is not on the classpath, Spring Modulith still verifies modules as usual; the additional DDD checks are not activated.

`detectViolations()` also uses the classpath-based default verifications. Thus, switching from `verify()` to `detectViolations()` to filter or report violations does not automatically disable DDD rules.

## Which dependencies activate DDD rules?

Spring Modulith integrates with the `org.jmolecules.integrations:jmolecules-archunit` artifact. To describe a domain model with annotations or interfaces, the project also needs a vocabulary artifact such as `org.jmolecules:jmolecules-ddd`.

If production source code uses DDD annotations, place `jmolecules-ddd` on the compile classpath. `jmolecules-archunit` is typically placed in test scope so the rules execute when architecture tests run.

Gradle example:

```groovy
dependencies {
    implementation("org.jmolecules:jmolecules-ddd")
    testImplementation("org.jmolecules.integrations:jmolecules-archunit")
}
```

Maven example:

```xml
<dependency>
    <groupId>org.jmolecules</groupId>
    <artifactId>jmolecules-ddd</artifactId>
</dependency>

<dependency>
    <groupId>org.jmolecules.integrations</groupId>
    <artifactId>jmolecules-archunit</artifactId>
    <scope>test</scope>
</dependency>
```

Manage compatible versions using the jMolecules and Spring Modulith BOMs according to your project's dependency management. jMolecules dependencies are declared as optional by Spring Modulith; you should not assume that merely adding `spring-modulith-core` pulls in all required DDD and ArchUnit libraries.

`jmolecules-archunit` also declares vocabulary artifacts such as `jmolecules-ddd` as optional. If domain code uses DDD annotations or interfaces, declare `jmolecules-ddd` directly to ensure types are available on the compile classpath and test runtime. If the vocabulary is missing while the ArchUnit integration is loaded, some version combinations may encounter missing-class errors when initializing the rule set.

If you only add `jmolecules-ddd` without `jmolecules-archunit`, the team can use the annotations and interfaces in source code, but Spring Modulith lacks the ArchUnit integration to automatically run DDD rules.

## How does jMolecules represent the DDD model?

jMolecules provides two ways to express a domain model:

1. **Annotation-based model:** mark classes or fields with annotations such as `@AggregateRoot`, `@Entity`, `@Identity`, `@ValueObject`, and `@Association`.
2. **Type-based model:** implement interfaces such as `AggregateRoot<T, ID>`, `Entity<T, ID>`, `Identifier`, and `Association<T, ID>` to express relationships directly in Java's type system.

Both approaches help tools recognize DDD semantics in source code. The type-based model can express aggregate ownership and identifier types directly in generic types; the annotation-based model requires fewer changes to existing inheritance hierarchies.

Annotation-based example:

```java
import java.util.UUID;

import org.jmolecules.ddd.annotation.AggregateRoot;
import org.jmolecules.ddd.annotation.Identity;

record OrderId(UUID value) {}

@AggregateRoot
class Order {

    @Identity
    private final OrderId id;

    Order(OrderId id) {
        this.id = id;
    }
}
```

Type-based example:

```java
import java.util.UUID;

import org.jmolecules.ddd.types.Association;
import org.jmolecules.ddd.types.AggregateRoot;
import org.jmolecules.ddd.types.Identifier;

record OrderId(UUID value) implements Identifier {}

class Order implements AggregateRoot<Order, OrderId> {

    private final OrderId id;

    Order(OrderId id) {
        this.id = id;
    }

    @Override
    public OrderId getId() {
        return id;
    }
}
```

In the type-based example, `Order` explicitly declares itself as an aggregate root and `OrderId` as the identifier type for that aggregate. The compiler can verify part of the type relationships; jMolecules ArchUnit adds structural checks across the analyzed set of classes.

## Commonly checked DDD rules

The `JMoleculesDddRules.all()` rule set focuses on constraints between the DDD building blocks recognized by jMolecules. Common error categories include:

### Entities and aggregate roots must have an identity

An entity has its own lifecycle and identifier. An aggregate root is also an entity and requires an explicit identity. In the annotation model, identity is typically marked with `@Identity` on a field or method. In the type-based model, an entity provides its ID type via `Identifiable<ID>` or its sub-interfaces.

Error example:

```java
@AggregateRoot
class Order {
    private String number;
}
```

If `number` is the identifier of the order, declare it as an identity according to the jMolecules model:

```java
@AggregateRoot
class Order {

    @Identity
    private final OrderId id;
}
```

A field name such as `id` or `number` alone is not enough for tools to conclude it is an identity if the model does not mark it in a way jMolecules recognizes.

### Entities must belong to a specific aggregate root

An aggregate root defines a consistency boundary. Entities inside an aggregate must be declared as belonging to that aggregate root. The type-based model expresses this through the first generic type parameter of `Entity<T, ID>`:

```java
import java.util.UUID;

import org.jmolecules.ddd.types.Entity;
import org.jmolecules.ddd.types.Identifier;

record OrderLineId(UUID value) implements Identifier {}

class OrderLine implements Entity<Order, OrderLineId> {

    private final OrderLineId id;

    @Override
    public OrderLineId getId() {
        return id;
    }
}
```

`OrderLine` explicitly declares that it belongs to the `Order` aggregate. Thanks to this, tools can detect an entity being used from an aggregate that does not own it, or an ownership relationship inconsistent with the declared model.

### Different aggregates reference each other via identity or Association

An aggregate should not hold a direct object reference to another aggregate root as if the two objects belonged to the same consistency boundary. Cross-aggregate references should go through an identity or `Association`.

Type-based example:

```java
import java.util.UUID;

import org.jmolecules.ddd.types.Association;
import org.jmolecules.ddd.types.AggregateRoot;
import org.jmolecules.ddd.types.Identifier;

record OrderId(UUID value) implements Identifier {}
record CustomerId(UUID value) implements Identifier {}

class Customer implements AggregateRoot<Customer, CustomerId> {

    private final CustomerId id;

    @Override
    public CustomerId getId() {
        return id;
    }
}

class Order implements AggregateRoot<Order, OrderId> {

    private final OrderId id;
    private final Association<Customer, CustomerId> customer;

    Order(OrderId id, CustomerId customerId) {
        this.id = id;
        this.customer = Association.forId(customerId);
    }

    @Override
    public OrderId getId() {
        return id;
    }
}
```

`Order` holds an association to `Customer` by identity. It does not directly hold a `Customer` object that has its own lifecycle and consistency boundary.

The annotation model can also use the `@Association` annotation to mark relationships to another aggregate. The exact declaration syntax should follow the annotation API and jMolecules version used by the project.

### Value objects must not reference identifiables

A value object is defined by its values and has no independent identity. Therefore, a value object should not contain direct references to entities or aggregates that have an identity.

Improper example:

```java
import org.jmolecules.ddd.annotation.ValueObject;

@ValueObject
record ShippingPreference(String instructions, Customer customer) {}
```

`Customer` is an aggregate with an identity. Putting that object inside a value object makes the value object depend on an object with its own lifecycle. Review the model: keep only the values that truly belong to `ShippingPreference` in the value object and place the association to the aggregate in the appropriate owning aggregate.

These constraints help the domain model clearly express consistency boundaries and reduce object graph sharing between aggregates.

## Spring Modulith tests automatically run DDD rules

Once the required dependencies are declared, the team does not need to call `JMoleculesDddRules.all()` in a separate ArchUnit test if the goal is to use Spring Modulith's default integration.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleAndDddArchitecture() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

When `jmolecules-archunit` and the appropriate DDD vocabulary are on the test runtime classpath, `verify()` applies DDD verification as well. If violations exist, the test fails and the message points to the relevant class or field.

If you want to capture the results to print or filter them, you can use:

```java
var violations = ApplicationModules.of(Application.class)
    .detectViolations();

violations.getMessages().forEach(System.err::println);
violations.throwIfPresent();
```

`detectViolations()` also considers the classpath-based default verifications. If you only print messages without calling `throwIfPresent()` or a corresponding assertion, the test may still pass even when DDD violations exist.

## Layering, onion, and hexagonal rules are not automatic like DDD rules

`jmolecules-archunit` provides multiple architectural rule sets. However, the fact that Spring Modulith automatically activates the DDD rules when dependencies are present does not mean all layered, onion, or hexagonal rules run automatically.

If you want to verify hexagonal architecture, register the rule explicitly:

```java
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(
    VerificationDepth.STRICT
);

var options = VerificationOptions.defaults()
    .andAdditionalVerifications(hexagonal);

ApplicationModules.of(Application.class).verify(options);
```

This example keeps the default verifications, including DDD rules if present on the classpath, and then adds the hexagonal rule in strict mode. Depending on the jMolecules version, the API also provides options for checking layered or onion architecture.

Distinguish between the two configuration methods:

| API | Effect |
|---|---|
| `VerificationOptions.defaults()` | Creates the default configuration and includes jMolecules verifications if the library is on the classpath |
| `andAdditionalVerifications(rule)` | Adds new rules alongside the default rules |
| `withAdditionalVerifications(rule)` | Defines a replacement set of additional verifications, disabling the default set |
| `withoutAdditionalVerifications()` | Disables additional verifications registered by default |

If you unintentionally use `withAdditionalVerifications()` or `withoutAdditionalVerifications()`, the team may accidentally drop the automatic DDD rules. When you want to keep defaults and add new rules, prefer `andAdditionalVerifications()`.

## Reading and handling DDD violations

Violation messages should be read alongside the building blocks the team has declared. For example:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Aggregate root missing identity | Identifying field or method not annotated | Declare `@Identity` or provide ID via the type-based model |
| Entity does not specify owning aggregate | Missing ownership relationship or incorrect generic type declaration | Identify the aggregate root that truly owns the entity |
| Aggregate directly references another aggregate | Object graph crosses a consistency boundary | Use an identifier or `Association` |
| Value object contains an entity/aggregate | Value object depends on an object with identity | Extract only needed values and place the association in the appropriate aggregate |
| Errors appear after adding dependencies | DDD verification was activated via classpath | Read the violation and decide whether to fix the model or intentionally adjust dependency scope |

Do not remove the ArchUnit dependency just to make tests pass if the project intentionally wants to enforce DDD. If the team is not ready to apply DDD rules to the entire codebase, define the scope of the model being checked or establish a clear migration plan. Removing the integration drops the DDD guardrails for all code within the scan scope.

## Common configuration mistakes

| Mistake | Result | How to Fix |
|---|---|---|
| Only adding `spring-modulith-core` | Optional jMolecules dependencies may not be pulled into the application | Explicitly declare the required artifacts |
| Having `jmolecules-ddd` without `jmolecules-archunit` | Annotations can be used, but ArchUnit DDD rules do not run automatically | Add `jmolecules-archunit` to the test runtime classpath |
| Having ArchUnit integration without DDD vocabulary | Missing annotations/interfaces or potential class errors when initializing rules | Add `jmolecules-ddd` and manage compatible versions |
| Only running test compilation | Does not execute `ApplicationModules.verify()` | Place verification in a test executed by CI |
| Using `withAdditionalVerifications()` when intending to append | The default rule set may be replaced | Use `andAdditionalVerifications()` |
| Assuming layering/onion/hexagonal run automatically with DDD | Those rules may not be registered | Create the `ArchRule` and add it with `VerificationOptions` |

## Workflow for integrating DDD rules into CI

1. Choose the DDD representation: annotation-based or type-based, fitting the existing domain structure.
2. Add `jmolecules-ddd` to the compile classpath if production sources use this vocabulary.
3. Add `jmolecules-archunit` to the test runtime classpath and manage versions with a compatible BOM.
4. Write an `ApplicationModules.of(Application.class).verify()` test to check both module boundaries and default DDD rules.
5. Read violation messages and fix identity, aggregate ownership, associations, or value objects according to the business model.
6. If layering, onion, or hexagonal verification is needed, register it explicitly with `VerificationOptions`.
7. Include the test in mandatory CI verification tasks so violating changes fail pull requests.
8. When upgrading Spring Modulith or jMolecules versions, re-run tests and review changes in the rule set.

## Self-assessment exercise

An application has two aggregates, `Order` and `Customer`. `Order` is annotated with `@AggregateRoot` but has no annotated identity field or method. It holds a `Customer` object directly. In addition, `ShippingAddress` is annotated with `@ValueObject` yet contains a `Customer` field.

After the team adds `jmolecules-archunit` and `jmolecules-ddd`, the `ApplicationModules.of(Application.class).verify()` test starts failing.

Answer the following:

1. Why did the same module test start detecting DDD errors after the dependencies were added?
2. How should `Order` declare its identity?
3. Why does holding `Customer` directly inside `Order` cross the aggregate boundary?
4. Why should `ShippingAddress` not contain a `Customer` object?
5. If the team also wants to check hexagonal architecture, how should `VerificationOptions` be changed?

One solution is to declare `OrderId` as the identity of `Order`, replace the direct `Customer` reference with `CustomerId` or `Association<Customer, CustomerId>`, and keep `ShippingAddress` containing only address values. When hexagonal verification is needed, create the rule with `JMoleculesArchitectureRules.ensureHexagonal(VerificationDepth.STRICT)` and add it using `andAdditionalVerifications()` to preserve the default DDD rules.

## Conclusion

Spring Modulith automatically adds DDD verification when jMolecules ArchUnit and the required DDD vocabulary are on the classpath. The rules help verify identity, entity ownership, cross-aggregate references, and value object independence. Layered, onion, or hexagonal rules must be registered explicitly when a project wants to enforce them. Manage dependencies clearly, use `VerificationOptions` as intended, and run `ApplicationModules.verify()` in CI to keep both module boundaries and the domain model consistent.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `VerificationOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [jMolecules — Domain-Driven Design Model](https://github.com/xmolecules/jmolecules)
- [jMolecules Integrations — ArchUnit Rules](https://github.com/xmolecules/jmolecules-integrations/tree/main/jmolecules-archunit)
- [Maven Central — `jmolecules-archunit`](https://central.sonatype.com/artifact/org.jmolecules.integrations/jmolecules-archunit)
