# Hexagonal Architecture Rules and Verification Depth

Spring Modulith can combine with jMolecules ArchUnit to check additional architectural conventions beyond application module boundaries. One example is Hexagonal Architecture (Ports and Adapters): business code communicates with the outside world through ports, while adapters handle translation between ports and technologies such as HTTP, databases, or message brokers.

jMolecules expresses these roles using annotations and provides `JMoleculesArchitectureRules.ensureHexagonal(...)` to create an `ArchRule`. You can choose `VerificationDepth` to adjust the strictness of the rules, then pass the rule into `VerificationOptions` and run it alongside `ApplicationModules.verify()`.

## 1. Two verification layers with different purposes

Spring Modulith and jMolecules address two complementary architectural scopes:

| Tool | What is verified |
|---|---|
| Spring Modulith `ApplicationModules.verify()` | Application module boundaries, dependency cycles, API/internal access, and `allowedDependencies` |
| jMolecules Hexagonal `ArchRule` | Application, Port, Adapter roles and dependency directions between roles in Hexagonal Architecture |

For example, Spring Modulith can verify that `orders` does not access internal packages of `inventory`. jMolecules can check deeper that application logic does not directly call an HTTP or database adapter, but goes through a port instead.

An architecture can pass module checks yet still violate Ports and Adapters rules inside a module. Combining both rule sets verifies both module boundaries and internal module structure.

## 2. Identifying roles in Hexagonal Architecture

In Hexagonal Architecture, the application core contains business logic and defines the required ports. Adapters sit at the edge of the system, translating external protocols or technologies into port calls, and converting results from ports back to external systems.

| jMolecules Role | Meaning | Example |
|---|---|---|
| `@Application` | Application logic inside the core | Order placement use case |
| `@Port` | General port representing a communication point | Interface communicating with another role |
| `@PrimaryPort` | Inbound port to trigger a use case | `PlaceOrderUseCase` |
| `@SecondaryPort` | Outbound port that the application needs to call external systems | `InventoryPort`, `OrderRepository` |
| `@Adapter` | General adapter at the edge of the system | Integration adapter |
| `@PrimaryAdapter` | Adapter bringing external requests into the application | REST controller, message consumer |
| `@SecondaryAdapter` | Adapter implementing an outbound port using a specific technology | JPA repository adapter, HTTP client |

`Primary` and `Secondary` describe the direction of interaction with the application core:

- A primary adapter receives requests from external actors or systems and calls a primary port.
- The application executes the use case and may use a secondary port to request external capabilities.
- A secondary adapter implements the secondary port using a database, HTTP API, filesystem, or message broker.

```text
Actor / HTTP / Message
        │
        ▼
  Primary Adapter
        │ calls
        ▼
    Primary Port
        │
        ▼
    Application
        │ calls
        ▼
   Secondary Port
        ▲
        │ implements
  Secondary Adapter
        │
        ▼
Database / HTTP / Broker
```

What matters is that the application core depends on the port abstraction. Adapters depend on the port to provide or consume that capability. The application does not need to know which specific controller, JDBC driver, or HTTP client performs the communication.

## 3. Assigning stereotypes with jMolecules annotations

jMolecules provides annotations in the `org.jmolecules.architecture.hexagonal` package. Interfaces and classes can be annotated directly in code.

Order placement use case example:

```java
package com.acme.shop.orders;

import org.jmolecules.architecture.hexagonal.PrimaryPort;

@PrimaryPort
public interface PlaceOrderUseCase {

    OrderId place(PlaceOrderCommand command);
}
```

Application service implementing the use case and using a secondary port:

```java
package com.acme.shop.orders;

import org.jmolecules.architecture.hexagonal.Application;

@Application
class PlaceOrderService implements PlaceOrderUseCase {

    private final InventoryPort inventory;

    PlaceOrderService(InventoryPort inventory) {
        this.inventory = inventory;
    }

    @Override
    public OrderId place(PlaceOrderCommand command) {
        inventory.reserve(command.productId(), command.quantity());
        // Create and save the order via the required ports.
        return OrderId.newId();
    }
}
```

Secondary port describing the capability the application needs:

```java
package com.acme.shop.orders;

import org.jmolecules.architecture.hexagonal.SecondaryPort;

@SecondaryPort
public interface InventoryPort {

    void reserve(ProductId productId, int quantity);
}
```

REST controller acting as a primary adapter:

```java
package com.acme.shop.orders.web;

import org.jmolecules.architecture.hexagonal.PrimaryAdapter;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@PrimaryAdapter
@RestController
class OrderController {

    private final PlaceOrderUseCase useCase;

    OrderController(PlaceOrderUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/orders")
    OrderId place(PlaceOrderCommand command) {
        return useCase.place(command);
    }
}
```

HTTP client or inventory integration adapter implementing the secondary port:

```java
package com.acme.shop.orders.inventory;

import org.jmolecules.architecture.hexagonal.SecondaryAdapter;
import org.springframework.stereotype.Component;

@SecondaryAdapter
@Component
class InventoryHttpAdapter implements InventoryPort {

    @Override
    public void reserve(ProductId productId, int quantity) {
        // Call the inventory API and convert the request/response.
    }
}
```

The types `OrderId`, `PlaceOrderCommand`, and `ProductId` in the example are application domain types. A real project must define them in its source code. jMolecules annotations are architectural metadata; they do not create Spring beans themselves, nor do they replace `@Service`, `@Component`, or dependency injection configuration.

## 4. What does hexagonal verification check?

`JMoleculesArchitectureRules.ensureHexagonal(...)` creates an ArchUnit rule that checks dependency relationships between Hexagonal roles. Main constraints include:

- Application code only accesses appropriate ports and does not depend directly on concrete adapters.
- Primary adapters and secondary adapters are checked according to their roles.
- Primary ports and secondary ports are checked according to their respective access directions.
- Types without stereotypes are still accounted for according to `VerificationDepth` and the configured verification scope.
- If a package is marked as an `ArchitecturalUnit` such as `@Hexagon`, jMolecules checks roles within each unit and relationships between units according to exposure/referrer policies.

These rules do not merely check package names. jMolecules uses stereotype annotations to classify types and ArchUnit to analyze references between them. Therefore, placing annotations with the right roles is essential for meaningful results.

You can mark a package as a separate Hexagon:

```java
@org.jmolecules.architecture.hexagonal.Hexagon
package com.acme.shop.orders;
```

`@Hexagon` helps jMolecules treat the package as an architectural unit and check relationships between units. If no unit is marked, the layer rules still apply across the entire analyzed set of types.

## 5. VerificationDepth adjusts strictness

`VerificationDepth` belongs to jMolecules ArchUnit and is used when creating a Hexagonal rule. It controls how layer constraints handle types that have not been fully classified with stereotypes. This is not package traversal depth, module layer count, or method call depth.

The two commonly used levels are:

| Level | Usage |
|---|---|
| `LENIENT` | Suitable when introducing stereotypes into an existing codebase incrementally; allows broader interaction scope in certain layer relationships |
| `STRICT` | Suitable when Application, Port, and Adapter roles are clearly declared; applies stricter layer constraints |

Spring Modulith 1.4 examples use `VerificationDepth.LENIENT`, whereas current documentation includes `VerificationDepth.STRICT` examples. Choose the level based on the completeness of your architectural metadata and the project's verification goals, not merely to make tests pass.

A practical rollout approach is starting with `LENIENT` during migration, adding stereotypes to key types, resolving violations, and switching to `STRICT` once boundaries are thoroughly described. If using `LENIENT` long-term, document unclassified areas and a plan to complete them.

## 6. Creating a Hexagonal ArchRule and adding it to Spring Modulith

The Spring Modulith reference illustrates creating a rule with `JMoleculesArchitectureRules.ensureHexagonal(VerificationDepth.STRICT)` and passing it into `VerificationOptions`:

```java
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(
        VerificationDepth.STRICT);

var options = VerificationOptions.defaults()
        .withAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(options);
```

In this example:

1. `ensureHexagonal(...)` creates an `ArchRule` applying Hexagonal Architecture with the selected strictness level.
2. `VerificationOptions.defaults()` creates the default verification options.
3. `withAdditionalVerifications(hexagonal)` sets the Hexagonal rule as the set of additional verifications to run.
4. `verify(options)` runs Spring Modulith's module structure rules along with the specified additional verifications.

Note: `withAdditionalVerifications()` replaces default additional verifications that are automatically registered via the classpath. Core Spring Modulith rules are still enforced. If you want to **keep** the default additional verifications and add a custom rule, use `andAdditionalVerifications()` instead of `withAdditionalVerifications()`.

## 7. New jMolecules API and compatibility

In jMolecules ArchUnit starting from version 0.34, the `ensureHexagonal(VerificationDepth)` overload was deprecated in favor of `HexagonalVerificationOptions`. With this version, the equivalent configuration looks like this:

```java
import org.jmolecules.archunit.HexagonalVerificationOptions;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonalOptions = HexagonalVerificationOptions.defaults()
        .withDepth(VerificationDepth.STRICT);

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(hexagonalOptions);

var options = VerificationOptions.defaults()
        .withAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(options);
```

Both API forms express the same intent of selecting verification depth, but the new options form allows configuring additional stereotype lookups, scope, exposure, and referrer policies. Check the `jmolecules-archunit` version managed in your application's dependency management before choosing the syntax. Do not upgrade jMolecules independently while ignoring compatibility with the Spring Modulith version in use.

## 8. Integrating into architecture tests

Place checks in a JUnit test so CI detects violations as soon as code changes:

```java
import org.jmolecules.archunit.HexagonalVerificationOptions;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class HexagonalArchitectureTests {

    @Test
    void verifiesModuleAndHexagonalBoundaries() {
        var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(
                HexagonalVerificationOptions.defaults()
                        .withDepth(VerificationDepth.STRICT));

        var options = VerificationOptions.defaults()
                .withAdditionalVerifications(hexagonal);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
```

This example uses the new jMolecules options API. If your project is using an older version without `HexagonalVerificationOptions`, use the `ensureHexagonal(VerificationDepth.STRICT)` overload demonstrated in the Spring Modulith reference.

When a rule fails, Spring Modulith throws `Violations`. Read the full message to identify the source type, target type, and violating role. A common error is an application service directly referencing `InventoryHttpAdapter` instead of `InventoryPort`. The usual fix is moving the port interface toward the application core and having the adapter implement that interface.

## 9. Distinguishing types of violations

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Application service depends on `@SecondaryAdapter` | Core depends on concrete technology | Define a `@SecondaryPort` and inject the abstraction |
| REST controller directly calls repository or external adapter | Primary adapter bypasses inbound use case/port | Route operations through `@PrimaryPort` |
| Secondary adapter directly references application implementation | Dependency direction is inverted | Have the adapter implement the port defined by the application |
| Unstereotyped type causes confusing violation | Role metadata is incomplete or verification depth is too strict for current code | Add stereotypes, review scope, or use an intentional transition level |
| Hexagonal rule passes but Modulith fails | Module boundaries are still violated | Fix `allowedDependencies`, API packages, or module cycles |
| Modulith passes but Hexagonal rule fails | Relationships inside the module are valid by package but violate Ports and Adapters roles | Fix dependency directions between Application, Port, and Adapter |

Verification depth should not be lowered simply to hide an incorrect dependency. Check annotations first, then verify that the rule classifies types accurately. Only change depth when it is an intentional migration choice and the team clearly understands the scope of relaxed constraints.

## 10. Phased adoption workflow

1. **Draw use case boundaries:** identify the application core, inbound entrypoints, and external capabilities required by the core.
2. **Apply stereotypes:** use `@Application`, `@PrimaryPort`, `@SecondaryPort`, `@PrimaryAdapter`, and `@SecondaryAdapter` on the proper roles.
3. **Mark architectural units if needed:** use `@Hexagon` on packages representing an architectural unit.
4. **Run LENIENT during migration:** detect incorrect relationships while allowing the team to complete metadata incrementally.
5. **Resolve violations:** route direct dependencies through ports, move interfaces toward the application core, or adjust adapters.
6. **Switch to STRICT:** once roles are clearly described and migration exceptions have been resolved.
7. **Combine with Modulith verification:** run `ApplicationModules.verify(options)` to verify both module boundaries and Hexagonal rules.
8. **Add to CI:** ensure architecture tests run alongside other tests on every code change.

## 11. Hexagonal verification checklist

- [ ] Key application services are annotated with `@Application`.
- [ ] Inbound use cases are represented by `@PrimaryPort`.
- [ ] Abstractions needed by the application are represented by `@SecondaryPort`.
- [ ] REST, CLI, or message entrypoints are annotated with `@PrimaryAdapter`.
- [ ] Adapters connecting to databases or external services are annotated with `@SecondaryAdapter`.
- [ ] Packages requiring independent verification are annotated with `@Hexagon` where appropriate.
- [ ] `LENIENT` or `STRICT` has been chosen according to phase and stereotype completeness.
- [ ] Compatibility of the `ensureHexagonal` API with the jMolecules version in use has been confirmed.
- [ ] Clear decision has been made between `withAdditionalVerifications()` and `andAdditionalVerifications()`.
- [ ] Architecture test calls `ApplicationModules.verify(options)` in CI.
- [ ] Verification depth is not lowered merely to ignore invalid dependencies.

Hexagonal rules add an internal role-verification layer within modules: the application depends on ports, and adapters implement or call ports at the system edge. When combining the right `VerificationDepth` with module verification, teams can detect both cross-module boundary violations and misdirected dependencies inside the application core.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [jMolecules – JMoleculesArchitectureRules source](https://github.com/xmolecules/jmolecules-integrations/blob/main/jmolecules-archunit/src/main/java/org/jmolecules/archunit/JMoleculesArchitectureRules.java)
- [jMolecules – HexagonalVerificationOptions API](https://javadoc.io/doc/org.jmolecules.integrations/jmolecules-archunit/latest/org/jmolecules/archunit/HexagonalVerificationOptions.html)
- [jMolecules – Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture/)
