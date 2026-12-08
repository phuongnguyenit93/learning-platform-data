# Controlling Direct, Transitive, and Cyclic Dependencies Across Modules

> Chapter: **Dependency Organization and Application Composition**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software with layered architecture. When a system is split into multiple packages or modules, we must control which module is allowed to use which module. This lesson focuses on three common relationship types: direct dependencies, transitive dependencies, and cyclic dependencies. Understanding these relationships helps keep architectural boundaries stable, reduces ripple effects during changes, and prevents one module from accidentally relying on another module's internals.

## 1. What Are Dependencies Between Modules?

A module is a source-code organizational unit with relatively clear boundaries and responsibilities. Depending on the project, a module can be a Gradle/Maven subproject, a Java Platform Module System (JPMS) module, or a group of packages governed by architectural conventions.

Module A depends on module B when A's source code or execution requires capabilities, data types, or components provided by B. For example, `orders-application` uses entities and rules from `orders-domain`, so Application has a dependency on Domain.

Dependencies can be represented by a directed graph:

```mermaid
flowchart LR
    A[orders-application] --> B[orders-domain]
    C[orders-jpa-adapter] --> A
    C --> B
    D[orders-bootstrap] --> A
    D --> C
```

Arrows point from the consuming module to the module it needs. In this diagram, Application uses Domain; the persistence adapter implements contracts published by Application; the bootstrap module wires components. There is no reverse dependency edge from Domain up to Application or from Application to concrete adapters.

The dependency graph can be viewed at multiple levels:

- **Package/class:** one class imports or calls a class in another package.
- **Build module:** a Gradle/Maven project declares a dependency on another project.
- **Java module (JPMS):** `module-info.java` declares readable modules using `requires`.
- **Runtime:** a component needs another library or service when the application runs.

These levels are related yet not identical. A class may import another package within the same build module; a build dependency may pull in transitive libraries; and a module may require a runtime service without directly calling its classes.

## 2. Direct Dependencies

A **direct dependency** exists when module A explicitly declares that it needs module B. In Java, this usually appears through importing B's types along with declaring the dependency in build configuration or `requires` in `module-info.java`.

For example, Application needs the `Order` type from Domain:

```java
package com.example.orders.application;

import com.example.orders.domain.Order;

public class CancelOrderService {
    public void cancel(Order order, String reason) {
        order.cancel(reason);
    }
}
```

With Gradle, the Application module can declare a direct project dependency:

```groovy
dependencies {
    implementation project(":orders-domain")
}
```

With JPMS, the Application module can declare:

```java
module com.example.orders.application {
    requires com.example.orders.domain;
}
```

Explicit declaration clarifies the architectural contract: Application genuinely needs Domain to compile and operate. When inspecting module configuration, readers can see which dependencies are intentional for the module.

A practical rule is that if module A's source code directly uses types from module C, declare a direct dependency on C according to the build mechanism in use. Do not rely on C accidentally appearing in the dependency graph because another module pulled it in. If B changes its dependency export configuration, A may fail to compile even though A's source code did not change.

## 3. Transitive Dependencies

A **transitive dependency** occurs when A depends on B, and B in turn depends on C. Then C lies on A's dependency path, even though A does not directly declare C:

```mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
```

For example:

- `orders-application` depends on `orders-domain`.
- `orders-domain` uses the `money-types` library.
- The graph has path A → B → C, so `money-types` is a transitive dependency on Application's path.

Distinguish **being present in the dependency graph** from **being permitted for direct use in source code**. Build tools determine whether transitive dependencies are placed on the consuming module's compile classpath or runtime classpath. This depends on configuration and scope, and not every system handles it the same way.

With Gradle's `java-library`, two common configurations are:

- `api`: the dependency is part of the module's public API and is placed on the consumer's compile classpath.
- `implementation`: the dependency serves internal implementation; consumers do not need to see it on their compile classpath merely because they depend on the current module, even though the dependency may still be needed at runtime.

Example:

```groovy
plugins {
    id "java-library"
}

dependencies {
    api project(":orders-domain")
    implementation "org.springframework:spring-context:..."
}
```

If a public method of Application returns `Order` from Domain, that type appears in the public API and consumers must be able to read `Order`; when using Gradle Java Library, `api` can be the appropriate configuration. If Spring is used only inside Application's implementation and does not appear in public API signatures, `implementation` is usually better suited.

In JPMS, `requires` creates a direct readability relationship; `requires transitive` lets modules depending on the current module also read the transitively declared module. Use `requires transitive` only when types from that other module are truly part of the public API and consumers need read access to them.

```java
module com.example.orders.application {
    requires transitive com.example.orders.domain;
    requires spring.context;
    exports com.example.orders.application.api;
}
```

The example above illustrates the meaning of `requires transitive`; actual module names and configuration must match the module descriptors of the libraries used.

### Why Must Transitive Dependencies Be Controlled?

Transitive dependencies can cause a consuming module to unintentionally rely on libraries it did not directly choose. A seemingly unrelated library can enter the classpath, affect versions, bloat deployment artifacts, or cause version conflicts.

A larger architectural risk arises when data types of a transitive dependency leak through a public API. Consumers start importing that type and depending on it. When the intermediate module swaps libraries or stops exporting the dependency, many consumers may have to be edited as well.

To maintain control:

- Keep implementation library types internal to the module owning them.
- Use domain/application-owned types for public contracts.
- Only export or transitively declare dependencies when consumers genuinely need those types.
- Declare a direct dependency if module source code uses it directly.
- Inspect dependency reports when adding or upgrading libraries to understand which path pulled a dependency in.

## 4. Cyclic Dependencies

A **cyclic dependency** occurs when a chain of modules loops back to the starting module. For example:

```mermaid
flowchart LR
    A[orders-application] --> B[orders-persistence]
    B --> C[orders-reporting]
    C --> A
```

Application calls persistence to save orders; persistence calls reporting to build reports; reporting in turn calls Application to fetch business state. Three modules form a cycle.

A direct cycle can also occur:

```mermaid
flowchart LR
    A[Module A] <--> B[Module B]
```

When A needs B and B also needs A, there is no longer a clear dependency direction between the two boundaries. Changing one module can force the other to change; testing and reusing individual modules becomes difficult.

In build systems, project dependency cycles are typically rejected by Gradle or Maven or result in an unexecutable task graph. With JPMS, the resolved module graph must have no `requires` cycles. At the package/class level within the same build module, cycles may still compile, yet they usually make the architecture hard to understand and can block future module extraction.

Not every back-and-forth call at runtime is automatically a source-code dependency cycle. For example, a callback can be passed via an interface so modules call back without importing each other's implementations. Examine the source-code dependency graph and contracts, not just the runtime sequence.

## 5. Why Do Cycles Make Architecture Hard to Maintain?

Cycles cause several problems:

- **Blurred responsibility boundaries:** hard to determine which module owns a rule or piece of data.
- **Cascading changes:** editing A's API can affect B, then loop back to A or other modules in the dependency ring.
- **Hard to test independently:** initializing A may require setting up B; testing B requires A.
- **Hard to reuse and deploy:** one module cannot be extracted for standalone use if it depends on a module on the reverse side.
- **Hard to layer:** modules can call across boundaries, making the direction across presentation/application/domain/infrastructure unclear.
- **Complex builds and releases:** a small change can trigger recompiling or releasing multiple modules together.

A cycle is sometimes a sign that modules were split by technical aspect or folder rather than reflecting true business ownership. Before adding an interface to treat the symptom, identify why the two modules need to know about each other.

## 6. How to Break Cycles by Inverting Dependency Direction

Suppose `orders-application` needs to write orders to a database, yet `orders-persistence` needs to call Application for rules or state. Instead of letting the two modules depend on each other, identify the capability Application needs and place a port on the Application side.

```mermaid
flowchart TD
    A[orders-application<br/>defines OrderStore] --> D[orders-domain]
    P[orders-persistence<br/>implements OrderStore] -.-> A
    P --> D
    B[orders-bootstrap] --> A
    B --> P
```

Here:

1. Application defines the `OrderStore` interface per use case needs.
2. Persistence adapter depends on Application to implement that interface.
3. Application calls the interface at runtime; the adapter executes SQL/JPA.
4. Bootstrap wires Application and adapter using Spring or another DI mechanism.

Example:

```java
// In orders-application
public interface OrderStore {
    Optional<Order> findById(UUID id);
    void save(Order order);
}
```

```java
// In orders-persistence
@Repository
public class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;

    public JpaOrderStore(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<Order> findById(UUID id) {
        return repository.findById(id).map(OrderEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        repository.save(OrderEntity.fromDomain(order));
    }
}
```

This is an illustrative example; mappings and transactions must be designed to fit the project. The key point is that the interface belongs to the side using the storage capability, while the adapter implements it. Application does not import concrete JPA classes.

## 7. Other Strategies to Handle Cycles

Not every cycle should be resolved with a new interface. Depending on the cause, choose among the following approaches:

| Strategy | When Appropriate | Notes |
|---|---|---|
| Invert dependency with a port | A business module needs a capability provided by infrastructure | Contract must express the caller's needs |
| Extract a small contract module | Two modules need to share a stable type or protocol | New module contains only genuinely shared concepts, avoiding becoming a `common` catch-all |
| Lift orchestration to a higher-level module | Two modules do not need to call each other directly; one use case can orchestrate both | Lower-level modules should not know about upper workflows |
| Use events or callbacks via abstractions | Two parts must coordinate without depending directly on each other | Must handle ordering, errors, retries, and consistency |
| Merge modules | Two modules always change together and the current boundary has no value | Do not keep a boundary merely because folders or projects were created |
| Remove unnecessary dependencies | Dependency arose from improper imports/helpers or shared utilities | Move functionality back to the module owning the right responsibility |

### Extracting a Shared Contract

If both `orders-application` and `orders-reporting` need an `OrderSummary` type, an `orders-contracts` module can be created containing only genuinely stable data types and interfaces:

```mermaid
flowchart TD
    A[orders-application] --> C[orders-contracts]
    B[orders-reporting] --> C
```

Both modules depend on the contract. The contract module should not depend backward on the two consuming modules. If `orders-contracts` starts accumulating logic, helpers, and data types from every domain, it becomes a dependency hub and reduces the value of modularization.

### Lifting Orchestration Upward

If module A needs a result from B and B needs an action from A merely because a workflow was split in the wrong place, that sequence can be lifted to a higher-level application or bootstrap module. This module depends on both A and B, calling each module's public API. The two underlying modules do not need to know each other.

## 8. Inspecting Transitive Dependencies in Gradle and JPMS

With Gradle, a module's dependency graph can be inspected using:

```shell
./gradlew :orders-application:dependencies --configuration compileClasspath
```

To find why a dependency appears, use `dependencyInsight`:

```shell
./gradlew :orders-application:dependencyInsight \
  --dependency spring-context \
  --configuration runtimeClasspath
```

These commands identify which module pulls in a library, which version is resolved, and the associated dependency path. When using Maven, the dependency tree can be inspected with `mvn dependency:tree`.

With JPMS, inspect `module-info.java` to understand which modules declare `requires`, `requires transitive`, `exports`, and `opens`. Do not use `requires transitive` merely to make consumers compile against an accidentally exposed type; check whether that type is truly part of the public API.

## 9. Automatically Checking Architecture Rules

Manual review is helpful yet struggles to catch every dependency as projects grow. ArchUnit enables writing architecture checks in Java and running them like normal tests. The tool analyzes compiled bytecode to inspect dependency relationships among classes, packages, and modules within the imported scope.

With JUnit 5, add the `archunit-junit5` test dependency to the module containing architecture tests, using a version compatible with the project's JDK and JUnit suite. Then create a test:

```java
@Test
void domainMustNotDependOnApplicationOrInfrastructure() {
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..application..", "..infrastructure..")
        .check(new ClassFileImporter().importPackages("com.example.orders"));
}
```

This rule prevents Domain from depending backward on Application or Infrastructure. Similar rules can be added so Presentation does not depend on persistence adapters, or Application does not import provider SDKs.

ArchUnit checks dependencies at the class/package level; it does not completely replace checking Gradle/Maven project graphs or JPMS readability graphs. Use the right tool for the right boundary level:

- Build tools check dependencies between projects/modules and the task graph.
- JPMS enforces module readability and exported packages.
- ArchUnit enforces dependency rules between classes/packages in compiled code.
- Review public APIs to catch internal dependency types leaking out.

## 10. Module Design Checklist

When adding or modifying a dependency, verify:

1. Which capability does this module need from the other module? Can it be described with a small API?
2. Is this a direct dependency or only appearing transitively via another module?
3. Does source code use types from a transitive dependency without declaring a direct dependency?
4. Are implementation library types exposed through public APIs?
5. Is there any path looping back to the starting module forming a cycle?
6. Does the dependency direction fit the responsibilities of Presentation, Application, Domain, and Infrastructure?
7. Can a port, contract module, upward orchestration shift, or removal of unnecessary dependencies be used?
8. Can this rule be checked automatically via build tools, JPMS, or ArchUnit?

If a module needs a dependency, declare it explicitly and limit what API is made public. If a cycle appears, revisit responsibility ownership and dependency direction before adding intermediate layers. The goal is a module graph that is easy to understand, clearly directed, and free of unintended cycles.

## Key Takeaways

- A direct dependency is a relationship explicitly declared by a module; a transitive dependency arises through an intermediate dependency path.
- Whether a transitive dependency appears on the compile classpath depends on the build tool and configurations such as Gradle `api`/`implementation` or JPMS `requires transitive`.
- If source code uses a module directly, declare a direct dependency rather than relying on an accidental transitive dependency.
- Cycles blur boundaries, increase change impact, and often cause issues for builds or module extraction.
- Cycles can be broken with Dependency Inversion, small contract modules, lifting orchestration upward, events/callbacks, sensible module merging, or dropping redundant dependencies.
- Use Gradle/Maven, JPMS, and ArchUnit to verify at the right level; do not rely solely on folder names to conclude the dependency graph is sound.
