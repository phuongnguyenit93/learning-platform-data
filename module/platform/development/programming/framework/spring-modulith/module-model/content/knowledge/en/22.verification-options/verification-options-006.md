# VerificationDepth and Strictness Levels

`VerificationDepth` is the strictness level option for the Hexagonal architecture rules provided by jMolecules that Spring Modulith can integrate into verification. The two commonly used levels are `LENIENT` and `STRICT`: the lenient level is suitable when a team is introducing stereotypes and ports/adapters into an existing codebase; the strict level enforces tighter constraints once the structure is clearly organized.

It is important to distinguish two verification layers. `ApplicationModules.verify()` checks Spring Modulith's application module boundaries, such as dependency cycles, internal package access, and `allowedDependencies`. `VerificationDepth` adjusts jMolecules's Hexagonal rules; it does not change the traversal depth of the module dependency graph and does not replace Spring Modulith's core checks.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, these two mechanisms complement each other: Spring Modulith protects boundaries between `orders`, `inventory`, `customers`; jMolecules verifies how classes inside a code region follow application, port, and adapter roles.

## 1. VerificationDepth Belongs to jMolecules, Not Spring Modulith Core

`VerificationDepth` resides in the jMolecules ArchUnit API, in the `org.jmolecules.archunit` package. It is used when creating architecture rules, such as Hexagonal Architecture rules via `JMoleculesArchitectureRules.ensureHexagonal(...)`.

Do not confuse `VerificationDepth` with:

- `ApplicationModules.verify()`: the method that runs application module structure checks.
- `VerificationOptions`: the configuration of additional checks executed by `ApplicationModules.verify(...)` or `detectViolations(...)`.
- Dependency depth or direct/transitive dependencies: how edges in the module graph are queried.

`VerificationDepth` adjusts the strictness of a group of jMolecules rules. If the project does not have jMolecules ArchUnit and the corresponding Hexagonal stereotypes on the classpath, this configuration does not create Hexagonal checks by itself.

## 2. LENIENT and STRICT

The `VerificationDepth` API provides two main choices:

| Level | Practical Meaning | When Suitable |
|---|---|---|
| `LENIENT` | Applies Hexagonal rules more permissively, allowing certain transitional structures or references when code is not yet fully annotated with stereotypes | Starting to adopt jMolecules for a legacy codebase or migrating module by module |
| `STRICT` | Tightens dependency directions between application, ports, and adapters; reduces direct access paths that bypass declared architectural roles | The codebase already has clear Hexagonal boundaries and the team wants to prevent regressions more strictly |

This is not a general quality scale for the whole application. It determines the constraint level of the generated Hexagonal rule. A module can pass Spring Modulith checks while still failing strict Hexagonal rules, because the two rule sets examine different aspects.

`LENIENT` does not mean ignoring all violations. It still checks relationships the rule can clearly identify, such as the roles of primary adapters, secondary adapters, and ports. Unannotated types or direct access paths may be relaxed depending on the jMolecules version and how classes are classified.

Do not interpret `LENIENT` as "ignore every class without annotations." Each jMolecules version builds the set of allowed layers for primary/secondary roles according to `VerificationDepth`; consult the Javadoc for your exact version and read the violation details instead of inferring from the level name alone.

`STRICT` does not fix architecture automatically either. When upgrading from lenient to strict, dependencies that were previously accepted may become violations. The team needs to inspect each reference path, identify missing ports or inaccurate stereotypes, and adjust the code accordingly.

## 3. Hexagonal Roles Checked by the Rules

jMolecules provides stereotypes to describe component roles in Hexagonal Architecture:

| Role | Typical Annotation | Responsibility |
|---|---|---|
| Application | `@Application` | Orchestrates use cases and application rules |
| Port | `@Port` | Communication contract between the application core and the outside |
| Primary port | `@PrimaryPort` | Entry point into a use case from an external actor or system |
| Secondary port | `@SecondaryPort` | Contract the application core needs to invoke external capabilities |
| Adapter | `@Adapter` | Component connecting the application to a technology or actor |
| Primary adapter | `@PrimaryAdapter` | Feeds requests from HTTP, messaging, CLI, or another actor into a primary port |
| Secondary adapter | `@SecondaryAdapter` | Implements a secondary port using a database, HTTP client, broker, or external system |

Example types in the `orders` module (each type placed in its own Java file):

```java
package com.acme.shop.orders;

import org.jmolecules.architecture.hexagonal.PrimaryPort;

@PrimaryPort
public interface PlaceOrder {

    void place(String orderId);
}
```

```java
package com.acme.shop.orders;

import org.jmolecules.architecture.hexagonal.SecondaryPort;

@SecondaryPort
public interface OrderRepository {

    void save(String orderId);
}
```

```java
package com.acme.shop.orders;

import org.jmolecules.architecture.hexagonal.Application;

@Application
public class PlaceOrderService implements PlaceOrder {

    private final OrderRepository repository;

    public PlaceOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public void place(String orderId) {
        repository.save(orderId);
    }
}
```

A primary adapter can be a controller calling `PlaceOrder`; a secondary adapter implements `OrderRepository` using JPA or JDBC. Hexagonal rules check dependency types between these roles according to the selected depth level.

## 4. Choosing LENIENT During Gradual Migration

An older codebase may not yet have enough ports. For example, a controller calls an application service directly, or an application service still references some components not yet extracted into secondary ports. Applying strict immediately can produce many violations at once and make it hard to determine migration order.

You can start with `LENIENT` to bring Hexagonal checks into the pipeline, then address code regions step by step:

1. Attach stereotypes to application, primary/secondary ports, and adapters that already have clear roles.
2. Identify dependencies crossing boundaries directly where a port should exist.
3. Extract the needed interfaces toward the application core.
4. Refactor existing adapters to implement the ports.
5. Re-run verification and monitor remaining violations.
6. Once key dependency paths are clear, switch the configuration to `STRICT`.

For example, in the initial phase you can use:

```java
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(
    VerificationDepth.LENIENT
);

var options = VerificationOptions.defaults()
    .withAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(options);
```

This example uses the overload accepting `VerificationDepth` illustrated in earlier Spring Modulith documentation. Starting with jMolecules 0.34, this convenience overload has been deprecated in favor of `HexagonalVerificationOptions`; the next section shows how to use the new API.

## 5. Using STRICT with the Current jMolecules API

With jMolecules ArchUnit 0.34 and later, create `HexagonalVerificationOptions`, set the depth, and pass the options into `ensureHexagonal(...)`:

```java
import org.jmolecules.archunit.HexagonalVerificationOptions;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.jmolecules.archunit.VerificationDepth;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var hexagonalOptions = HexagonalVerificationOptions.defaults()
    .withDepth(VerificationDepth.STRICT);

var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(hexagonalOptions);

var verificationOptions = VerificationOptions.defaults()
    .withAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(verificationOptions);
```

In this example:

1. `HexagonalVerificationOptions.defaults()` creates the default configuration for the Hexagonal check suite.
2. `withDepth(VerificationDepth.STRICT)` selects the strictness level.
3. `ensureHexagonal(...)` creates the corresponding ArchUnit rule.
4. `VerificationOptions.defaults().withAdditionalVerifications(...)` attaches that rule to the application module check.
5. `verify(verificationOptions)` runs Spring Modulith checks along with the additional rule.

When a project still uses an older jMolecules version, check the Javadoc of the actual dependency before applying the new options API. Do not mix old and new examples if the classpath does not have the matching version.

## 6. Distinguishing Module Checks from Hexagonal Checks

The two rule sets run together in a single verification pass, but protect different boundaries:

| Aspect | Spring Modulith Core | jMolecules Hexagonal with VerificationDepth |
|---|---|---|
| Dependency cycles between application modules | Yes | Not the primary focus |
| Internal package access of a `CLOSED` module | Yes | Does not replace this rule |
| `allowedDependencies` | Yes | Does not replace the module allowlist |
| Application, primary/secondary port, adapter roles | Does not classify in detail by Hexagonal stereotypes | Yes |
| Lenient/strict levels | Does not use `VerificationDepth` | Yes |
| Unit of checking | Application modules and packages | Relationships between classes by architectural stereotype |

For example, `orders` may depend only on `inventory::api` and create no cycles, thus passing module rules. Yet if a controller in `orders` calls a secondary adapter directly instead of going through the primary port/application flow under Hexagonal rules, jMolecules can still report a violation.

Conversely, a class structure may comply with Hexagonal rules, while `orders` imports the `inventory.internal` package of a `CLOSED` module. In that case, Spring Modulith still reports a module boundary violation.

## 7. jMolecules Can Be Activated Automatically Based on Classpath

Spring Modulith can integrate jMolecules ArchUnit rules. Depending on configuration and dependency versions, additional checks detected from the classpath may automatically participate in `ApplicationModules.verify()`.

This has several consequences:

- Adding jMolecules ArchUnit or architectural annotations may cause verification tests to start detecting more violations.
- A test that previously only checked module boundaries may fail because DDD or Hexagonal rules are additionally activated.
- Read the violation type and the rule that produced it to know whether to fix packages/modules or fix class roles.
- Do not disable all additional verifications just to make tests pass if the project aims to protect both modules and Hexagonal architecture.

If you need explicit control over which rules run, create `VerificationOptions` explicitly. You can add a specific Hexagonal rule using `withAdditionalVerifications(...)`. Some versions also provide an option to drop additional verifications; only use it when the team intentionally separates verification scopes and still has separate tests for the removed rules.

## 8. Reading and Handling Violations When Increasing Strictness

When switching from `LENIENT` to `STRICT`, do not look only at the error count. Classify by dependency direction:

| Clue in Violation | Question to Ask | Common Fix |
|---|---|---|
| Primary adapter directly references implementation | Is the adapter calling the proper primary port? | Route the call through a primary port/use case |
| Application service references concrete database adapter | Is the application core depending on storage technology? | Create a secondary port and have the adapter implement it |
| Secondary adapter depends back on application implementation | Is the adapter orchestrating use cases? | Move orchestration to the appropriate application service or port |
| Unannotated class is misclassified | Is the class's role clear? | Add a stereotype or reorganize package/role |
| Dependency between two modules uses wrong API | Is this a package boundary or Hexagonal violation? | Check `NamedInterface`, `allowedDependencies`, and ports/adapters |

A violation is not always solved by adding an annotation. Stereotypes must reflect actual responsibility. If a class acts as both an adapter and a use case, you may need to split responsibilities rather than adding multiple annotations.

You can call `detectViolations()` to retrieve violation results for reporting or policy filtering:

```java
var violations = ApplicationModules.of(ShopApplication.class)
    .detectViolations(verificationOptions);

System.out.println(violations);
violations.throwIfPresent();
```

`detectViolations(options)` executes verification with the selected options and returns the set of violations. `throwIfPresent()` fails the test if violations remain. In the main pipeline, preserve failing behavior when unacceptable violations exist.

## 9. Roadmap for Upgrading from LENIENT to STRICT

You can break the migration into manageable stages:

1. **Establish a baseline.** Enable the Hexagonal rule at `LENIENT` and record the initial set of violations.
2. **Standardize stereotypes.** Apply `@Application`, `@PrimaryPort`, `@SecondaryPort`, `@PrimaryAdapter`, and `@SecondaryAdapter` according to actual roles.
3. **Extract ports.** Route dependencies from the application core to external technologies through secondary ports.
4. **Isolate adapters.** Ensure controllers, message listeners, and database adapters do not mix use cases with integration details.
5. **Resolve violations module by module.** Prioritize business modules that change frequently or have many adapters.
6. **Test strict on a limited scope.** If options support scoping, use a small scope to evaluate first; then expand gradually.
7. **Run strict application-wide.** Once modules comply, switch the depth to `STRICT` in the main architecture test.
8. **Keep checks in CI.** Every dependency or stereotype change must continue passing verification.

Do not keep `LENIENT` indefinitely without a migration goal. If the project decides not to adopt strict, clearly document which rules are relaxed and the architectural rationale.

## 10. Common Misconceptions

- **"VerificationDepth is a Spring Modulith enum."** It belongs to jMolecules ArchUnit and is used to configure architectural rules such as Hexagonal Architecture.
- **"STRICT makes ApplicationModules inspect deeper into the dependency graph."** It tightens Hexagonal rules; core module checks remain a separate rule set.
- **"LENIENT checks nothing."** It still enforces Hexagonal constraints, while permitting certain broader transitional relationships.
- **"STRICT only requires adding annotations."** Annotations must reflect true roles; wrong-direction dependencies usually require port/adapter refactoring.
- **"ApplicationModules.verify() only runs Spring Modulith rules."** If jMolecules integration is present and configured, additional rules can run alongside them.
- **"Adding jMolecules automatically fixes the architecture."** The library only analyzes and reports violations; the team must fix the code or intentionally adjust policy.
- **"The ensureHexagonal(VerificationDepth) overload is always the latest API."** jMolecules 0.34 deprecated this overload in favor of `HexagonalVerificationOptions`.
- **"Disabling additional verifications is the way to handle every error."** That can drop DDD/Hexagonal checks the team wants to protect; identify the exact failing rule.

## Conclusion

jMolecules's `VerificationDepth` adjusts the strictness of Hexagonal Architecture rules, commonly using `LENIENT` when migrating legacy codebases and `STRICT` once ports/adapters are clearly organized. It is not a Spring Modulith dependency depth setting. `ApplicationModules.verify()` continues to protect the dependency graph, API packages, and `allowedDependencies`; jMolecules adds checks for application, port, and adapter roles. With jMolecules 0.34+, prefer configuring `HexagonalVerificationOptions.defaults().withDepth(...)` and attaching the rule to `VerificationOptions`. Increase strictness on a planned roadmap, resolve violations by clarifying dependency directions, and keep both check groups in CI.

## References

- [Spring Modulith 2.2 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [jMolecules Integrations — JMoleculesArchitectureRules source](https://github.com/xmolecules/jmolecules-integrations/blob/main/jmolecules-archunit/src/main/java/org/jmolecules/archunit/JMoleculesArchitectureRules.java)
- [jMolecules ArchUnit — HexagonalVerificationOptions API](https://javadoc.io/doc/org.jmolecules.integrations/jmolecules-archunit/latest/org/jmolecules/archunit/HexagonalVerificationOptions.html)
- [jMolecules ArchUnit — VerificationDepth API](https://javadoc.io/doc/org.jmolecules.integrations/jmolecules-archunit/latest/org/jmolecules/archunit/VerificationDepth.html)
