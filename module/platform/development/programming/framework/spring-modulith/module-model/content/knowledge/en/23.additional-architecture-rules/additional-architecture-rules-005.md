# Enable Only Rules Matching the Application Model

Spring Modulith checks boundaries between Application Modules, but an application may also need architecture rules inside each module. For example, a team might organize code according to Layered Architecture, Hexagonal Architecture, or Onion Architecture. Each model has different dependency directions and component identification mechanisms; enabling every available rule set simultaneously can impose constraints that conflict with the actual design.

The principle is to choose **rules that accurately describe the architecture the application uses**. Keep Spring Modulith's core verification to protect module boundaries, then add jMolecules or ArchUnit for the needed internal rules. This lesson helps distinguish verification layers, choose rule sets according to the model, and limit scope to avoid imposing an unsuitable architecture.

## 1. Separate module verification from architecture-style verification

Spring Modulith and jMolecules address two related yet distinct scopes.

**Spring Modulith** checks structure at the Application Module level:

- The dependency graph between modules has no cycles.
- Modules only reference types belonging to an exposed API package or Named Interface.
- If a module declares **allowedDependencies**, actual dependencies must be in the allowlist.

**Architecture-style rules** check how types and dependencies are organized within the analyzed code scope, for example:

- Controller/interface layer only calls the application layer.
- Domain code does not depend on adapters or infrastructure frameworks.
- Ports and adapters adhere to Hexagonal Architecture roles.
- Rings of Onion Architecture only reference in permitted directions.

Therefore, an application can pass **ApplicationModules.verify()** yet still violate Layered or Hexagonal Architecture. Conversely, an internal rule set can PASS while the dependency graph between Application Modules still contains cycles or accesses internal packages.

Keep the two verification layers separate in your test design:

~~~text
ApplicationModules.verify()
        |
        +-- Module boundaries
        |     +-- Acyclic module dependencies
        |     +-- API / Named Interface access
        |     +-- allowedDependencies
        |
        +-- Additional architecture rules
              +-- DDD rules
              +-- Layered OR Hexagonal OR Onion
              +-- Team-specific ArchRules
~~~

## 2. Identify the architectural model currently in use

Before adding rules, describe the actual architecture of the codebase. Do not choose a rule simply because a model name is popular or because the library happens to provide a check method.

| Indicators in the application | Suitable model | What to check |
|---|---|---|
| Code is split into interface, application, domain, and infrastructure layers | Layered Architecture | Dependency direction between layers |
| Use cases at the center, communicating via ports; adapters connect HTTP, database, or external systems | Hexagonal Architecture | Adapters, ports, and application code reference the right roles |
| Domain model at the center, surrounded by application/service ring, and infrastructure in the outer ring | Onion Architecture | Dependencies point inward across rings |
| Uses aggregate, entity, value object, repository, and domain event per DDD | DDD building blocks | Relationships and usage of domain concepts |
| Has custom conventions outside the models above | Custom architecture | Which packages/types are allowed to depend on each other |

A modular monolith application can still use one of the models above inside each module. Module boundaries answer which business area owns a type; architecture-style rules answer in which direction types within that area are allowed to depend on each other.

If the application is in a transition phase, pick a small scope that already conforms to the model first. Do not apply strict rules to the entire legacy codebase when most packages lack metadata or stable boundaries.

Spring Modulith has an optional integration with jMolecules ArchUnit. When the corresponding library is on the classpath, Spring Modulith automatically runs the DDD and architectural verifications provided by the integration. Maven dependency example:

~~~xml
<dependency>
    <groupId>org.jmolecules.integrations</groupId>
    <artifactId>jmolecules-archunit</artifactId>
    <scope>test</scope>
</dependency>
~~~

Manage versions via dependency management or declare a version compatible with your project's Spring Modulith and jMolecules versions. If only writing custom ArchRules, ArchUnit is needed on the test compile classpath.

## 3. Layered Architecture: choose rules when the application truly has layers

Layered Architecture is suitable when an application separates responsibilities into clearly ordered layers. jMolecules provides annotations to mark layers:

| Annotation | Role |
|---|---|
| **@InterfaceLayer** | External communication, such as web or API |
| **@ApplicationLayer** | Use case orchestration |
| **@DomainLayer** | Business rules and domain model |
| **@InfrastructureLayer** | Technical details such as persistence or integration |

Example:

~~~java
import org.jmolecules.architecture.layered.InterfaceLayer;
import org.springframework.web.bind.annotation.RestController;

@InterfaceLayer
@RestController
class OrderController {
}
~~~

~~~java
import org.jmolecules.architecture.layered.ApplicationLayer;
import org.springframework.stereotype.Service;

@ApplicationLayer
@Service
class PlaceOrderService {
}
~~~

~~~java
import org.jmolecules.architecture.layered.DomainLayer;

@DomainLayer
class Order {
}
~~~

~~~java
import org.jmolecules.architecture.layered.InfrastructureLayer;
import org.springframework.stereotype.Repository;

@InfrastructureLayer
@Repository
class JpaOrderRepository {
}
~~~

Once types are properly annotated with stereotypes, you can use jMolecules' Layered rule:

~~~java
import org.jmolecules.archunit.JMoleculesArchitectureRules;

var layered = JMoleculesArchitectureRules.ensureLayering();
~~~

**ensureLayering()** allows a layer to access lower layers according to jMolecules' Layered Architecture model. If the application requires stricter rules, **ensureLayeringStrict()** allows access only to the immediately adjacent layer in order.

~~~java
var layeredStrict = JMoleculesArchitectureRules.ensureLayeringStrict();
~~~

Choose the strict level based on actual structure. If the application intentionally lets the application layer directly access repositories/infrastructure, the strict rule may report errors even though it was an intentional design choice. If you want to force every call to pass through the adjacent layer, strict is more appropriate.

## 4. Hexagonal Architecture: choose rules when ports and adapters are the primary boundary

Hexagonal Architecture is suitable when use cases do not directly depend on communication or storage mechanisms. Application code defines ports; adapters implement or call those ports at the outer boundary.

Commonly used stereotypes:

| Annotation | Role |
|---|---|
| **@Application** | Application/use case logic |
| **@Port** | Communication contract |
| **@PrimaryPort** | Port called by external actors |
| **@SecondaryPort** | Port used by application code to call outward |
| **@Adapter** | Adapter at the boundary |
| **@PrimaryAdapter** | Adapter receiving requests from actors, e.g., REST controller |
| **@SecondaryAdapter** | Adapter connecting to external systems, e.g., database or payment gateway |

Illustrative example:

~~~java
import org.jmolecules.architecture.hexagonal.Application;

@Application
class PlaceOrderUseCase {
    // Orchestrate the order placement business logic.
}
~~~

~~~java
import org.jmolecules.architecture.hexagonal.SecondaryPort;

@SecondaryPort
interface InventoryPort {
    boolean reserve(String orderId);
}
~~~

~~~java
import org.jmolecules.architecture.hexagonal.SecondaryAdapter;
import org.springframework.stereotype.Component;

@SecondaryAdapter
@Component
class InventoryHttpAdapter implements InventoryPort {

    @Override
    public boolean reserve(String orderId) {
        return true;
    }
}
~~~

jMolecules Hexagonal rule:

~~~java
import org.jmolecules.archunit.JMoleculesArchitectureRules;

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal();
~~~

With newer jMolecules versions, verification depth can be configured via **HexagonalVerificationOptions**:

~~~java
import org.jmolecules.archunit.HexagonalVerificationOptions;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;

var hexagonalStrict = JMoleculesArchitectureRules.ensureHexagonal(
    HexagonalVerificationOptions.defaults()
        .withDepth(VerificationDepth.STRICT)
);
~~~

This rule fits when the application genuinely defines ports, adapters, and application code following Hexagonal Architecture. If the codebase simply uses services/repositories in a layered style without distinguishing primary/secondary ports, enabling strict Hexagonal checks may force the team to add stereotypes that do not reflect the design.

## 5. Onion Architecture: choose rules when the application is organized into rings

Onion Architecture places the domain at the center and organizes responsibilities around it in rings. Dependencies should point inward; infrastructure sits in the outer ring and should not be a prerequisite for the domain model to function.

jMolecules provides two rule variants:

- **ensureOnionSimple()** for a simplified Onion modeling approach.
- **ensureOnionClassical()** for classical Onion structure with finer-grained rings.

Rings are recognized via their respective stereotypes. The simple variant uses **@DomainRing**, **@ApplicationRing**, and **@InfrastructureRing**; the classical variant uses annotations such as **@DomainModelRing**, **@DomainServiceRing**, **@ApplicationServiceRing**, and the classical infrastructure ring. Only annotate types according to their actual roles in the current design.

Example using the simple rule:

~~~java
import org.jmolecules.archunit.JMoleculesArchitectureRules;

var onion = JMoleculesArchitectureRules.ensureOnionSimple();
~~~

If the codebase uses classical rings such as domain model, domain service, application service, and infrastructure, you can choose:

~~~java
var onionClassical = JMoleculesArchitectureRules.ensureOnionClassical();
~~~

These rules rely on jMolecules stereotypes/annotations to identify rings. Verify that types are properly annotated before enabling the rule; otherwise, results may not reflect the structure the team aims to protect.

## 6. DDD rules do not equal an architecture style

Domain-Driven Design provides vocabulary and building blocks such as aggregate, entity, value object, repository, domain event, and domain service. DDD does not mandate whether an application uses Layered, Hexagonal, or Onion Architecture.

jMolecules provides **JMoleculesDddRules** to check the consistency of DDD concepts expressed via annotations or types:

~~~java
import org.jmolecules.archunit.JMoleculesDddRules;

var dddRules = JMoleculesDddRules.all();
~~~

Choose DDD rules when the application actually uses DDD stereotypes or abstractions and the team wants to verify how they are combined. You can use DDD rules alongside an appropriate architecture style, but do not treat them as proof that the application complies with Hexagonal or Onion.

For example, a module with aggregates and value objects can still be organized using layered architecture. Another module might use ports/adapters. What matters is applying each rule to the right scope and matching how the team models the system.

## 7. Define custom ArchRules for project-specific conventions

If the application does not strictly follow a standard model, verify only the specific principles actually needed using ArchUnit.

For example, the domain package must not depend directly on adapters:

~~~java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;

ArchRule domainMustNotDependOnAdapters = noClasses()
    .that().resideInAPackage("..domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage("..adapter..")
    .because("domain logic must be independent of external adapters");
~~~

Or simply forbid the orders module from depending on inventory's web package:

~~~java
ArchRule ordersMustNotDependOnInventoryWeb = noClasses()
    .that().resideInAPackage("..orders..")
    .should().dependOnClassesThat()
    .resideInAnyPackage("..inventory.web..");
~~~

Custom rules are suitable when:

- The actual architecture is a custom variant that does not completely match Layered/Hexagonal/Onion.
- Only certain modules follow a particular convention.
- The team wants to verify a specific dependency without annotating stereotypes across the entire codebase.
- Standard rules are too strict or too broad for the scope needing protection.

Matchers should be scoped to clear packages and responsibilities. Avoid rules like **..service..** or **..common..** if identically named packages across multiple bounded contexts carry different meanings.

## 8. Register the right rule set in VerificationOptions

After choosing a rule, you can pass it to Spring Modulith using **VerificationOptions**.

If you want to add a custom rule while keeping the default additional verifications:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var options = VerificationOptions.defaults()
    .andAdditionalVerifications(domainMustNotDependOnAdapters);

ApplicationModules.of(ShopApplication.class).verify(options);
~~~

If you want to replace the default additional verifications set with the exact rules chosen:

~~~java
var options = VerificationOptions.defaults()
    .withAdditionalVerifications(
        JMoleculesDddRules.all(),
        hexagonal
    );

ApplicationModules.of(ShopApplication.class).verify(options);
~~~

The two methods have different semantics:

| Method | Result |
|---|---|
| **andAdditionalVerifications(rule)** | Keeps the default additional verifications and adds new rules |
| **withAdditionalVerifications(rule)** | Replaces the default additional verifications with the passed-in rule set |
| **withoutAdditionalVerifications()** | Disables the default additional verifications |

Spring Modulith's core rules still run. If jMolecules is on the classpath and Spring Modulith automatically registers additional checks, decide explicitly whether to keep those checks or replace them with the selected rule set. Do not use **withAdditionalVerifications()** merely to add a rule; in that case, use **andAdditionalVerifications()**.

## 9. Do not enable Layered, Hexagonal, and Onion just because they are available

Each architecture style describes a different organizational approach and dependency direction:

| Rule set | When appropriate | Risk if misapplied |
|---|---|---|
| Layered | Code has clear interface, application, domain, infrastructure layers | May forbid dependency paths the application intentionally uses |
| Hexagonal | Application code communicates via ports and adapters | May require port/adapter stereotypes not reflected in the codebase |
| Onion | Domain sits in rings and dependencies point inward | May not fit the current layer or adapter structure |
| DDD rules | Project uses DDD building blocks and corresponding stereotypes | May report errors if annotations do not reflect actual modeling |
| Custom ArchRule | Project has a specific convention | Overly broad rules may forbid valid dependencies |

Do not enable all three style rules on the same package just to "check more thoroughly." They can impose differing expectations on layers, ports, adapters, and rings. If the application has a mixed architecture, separate the scopes:

- Use Layered rules for packages or modules that genuinely follow layered design.
- Use Hexagonal rules for bounded contexts organized around ports/adapters.
- Use Onion rules for domain areas organized by rings.
- Use custom ArchRules for the remainder or for cross-cutting conventions.

If the rule library supports scoping, configure scope by package or architectural unit rather than running a single global rule across all types.

## 10. Choose rules based on codebase maturity

Not every application is ready for strict verification right away.

| Codebase state | How to start |
|---|---|
| No clear layers/stereotypes yet | Run only Spring Modulith core rules; establish boundaries first |
| Layer packages exist but metadata is incomplete | Add stereotypes per area and run rules on a small scope |
| Standardized on Layered or Hexagonal | Run the corresponding rule; choose an appropriate strictness |
| Mixed legacy code and new modules | Protect new modules with clear rules; avoid global rules that cannot yet be satisfied |
| Stable and documented architecture | Include appropriate rules in CI and treat violations as errors to fix |

A safe rollout approach is enabling the rule in a single bounded context, resolving violations, and expanding scope once remaining packages are organized accordingly. This keeps rules an accurate reflection of the architecture rather than a wishlist misaligned with the code.

## 11. Verify that rules check the right scope

After registering verifications, keep the architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ArchitectureTests {

    @Test
    void verifiesModulesAndSelectedArchitectureRules() {
        var options = VerificationOptions.defaults()
            .andAdditionalVerifications(domainMustNotDependOnAdapters);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
~~~

When a rule fails, read the violation and check:

1. Do the source and target types belong to the intended package scope?
2. Do the stereotypes/annotations accurately describe their real roles?
3. Is the rule enforcing a different architectural model from that package's model?
4. Is the dependency truly wrong, or an exception that needs to be expressed via a port, interface, or another rule?
5. Can the scope be narrowed so the rule checks only the intended bounded context?

Do not delete rules or disable all additional verifications just to make tests PASS. If a rule is unsuitable, replace it with one that describes the architecture more accurately and document the reason.

## 12. Checklist before enabling an additional architecture rule

- [ ] Identified the actual model of the checked packages/modules.
- [ ] Distinguished module boundaries from internal layers, ports, adapters, or rings within modules.
- [ ] Selected Layered, Hexagonal, or Onion only when the codebase has the corresponding structure.
- [ ] Annotated stereotypes so jMolecules identifies components accurately.
- [ ] Decided whether to retain classpath-based automatic DDD verification.
- [ ] Used **andAdditionalVerifications()** to append or **withAdditionalVerifications()** to replace intentionally.
- [ ] Custom ArchRules have clear scope and understandable violation messages.
- [ ] Executed **ApplicationModules.verify(options)** alongside necessary behavioral tests.
- [ ] Included rules in CI at a scope the team can maintain.

Enabling only rules that match the application model ensures verification protects the architecture the team is actually building. Spring Modulith keeps modules independent and controls cross-module APIs; jMolecules and ArchUnit add constraints for DDD, layers, ports, adapters, rings, or custom conventions. When the right scope and rules are chosen, verification results become a clear architectural contract maintainable across changes.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): core module rules, jMolecules integration, and configuring additional verifications.
- [jMolecules ArchUnit — README](https://github.com/xmolecules/jmolecules-integrations/tree/main/jmolecules-archunit): using DDD and architecture rules in ArchUnit.
- [JMoleculesArchitectureRules source](https://github.com/xmolecules/jmolecules-integrations/blob/main/jmolecules-archunit/src/main/java/org/jmolecules/archunit/JMoleculesArchitectureRules.java): Layered, Hexagonal, and Onion rules with their corresponding options.
- [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html): writing and evaluating custom ArchRules.
