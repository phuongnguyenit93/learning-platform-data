# Dependencies via Annotations and Metadata

A Java class may **declare no fields, parameters, or return types** from another module and still create an architectural dependency through annotations. For example, a configuration class in the `orders` module written with `@Import(InventoryPersistenceConfiguration.class)` directly references a type inside the `inventory` module. Even if the configuration class has not been instantiated by Spring, the reference to `InventoryPersistenceConfiguration.class` is already embedded in the metadata of the compiled Java bytecode.

By contrast, `@Qualifier("inventoryService")` or `@Table(name = "inventory_stock")` only contains **string values**. They may express runtime coupling, but they do not by themselves create a *Java-type* dependency edge to the `inventory` module simply because the string contains the word "inventory".

This lesson belongs to the **Dependency rules** chapter within the scope of `SPRING_MODULITH_VERIFICATION_TESTING`: verifying Spring Modulith boundaries with `ApplicationModules` and dependency rules, combined with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent architecture-breaking changes. The focus here is **accurately reading dependencies formed via annotations/metadata**, distinguishing policy declarations in Spring Modulith from actual dependencies in code.

## 1. Why Can Annotations Also Create Dependencies?

An annotation is a special kind of Java type. When a class A uses an annotation defined by module B, A already has to know B's **annotation type**. Beyond the annotation name itself, annotation attributes can also hold values such as `SomeClass.class`, enums, nested annotations, or `Class<?>[]` arrays. `Class`-typed values can create additional references to the specified classes.

Suppose the application is organized according to default module detection:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   └── internal
│       ├── OrdersConfiguration.java
│       └── StockChangeHandler.java
└── inventory
    ├── InventoryFeature.java
    ├── events
    │   ├── package-info.java
    │   └── StockAdjusted.java
    └── internal
        └── InventoryPersistenceConfiguration.java
```

`orders` and `inventory` are two *application modules*. The packages `inventory.events` and `inventory.internal` are sub-packages of the `inventory` module; they do not automatically become sibling application modules. Under the typical closed-module model, the `inventory` root package is the default API; sub-packages may only be used from other modules if exposed via an appropriate mechanism, such as a *named interface*.

If a class inside `orders` carries an annotation containing a type reference owned by `inventory`, the directed edge is:

```mermaid
flowchart LR
    O[Module orders] -->|annotation or type value| I[Module inventory]
```

**The arrow always points from the site containing the declaration/reference to the owner of the referenced type**, regardless of whether that annotation causes a bean to run at runtime.

## 2. Three Common Forms of Reference

| Case in module `orders` | What is referenced | Is there a type edge `orders → inventory`? |
| --- | --- | --- |
| `@InventoryFeature`, where `InventoryFeature` is defined by `inventory` | B's annotation type | **Yes** |
| `@Import(InventoryPersistenceConfiguration.class)` | A `Class` value belonging to B | **Yes** |
| `@ConditionalOnClass(InventoryFeature.class)` | A `Class` value belonging to B | **Yes** |
| `@Qualifier("inventoryService")` | Bean name string; annotation from Spring library | **Cannot infer an edge to inventory from this annotation** |
| `@ConditionalOnClass(name = "com.example.shop.inventory.InventoryFeature")` | Class name as a string | **No static type reference to InventoryFeature from the string value alone** |
| `@Table(name = "inventory_stock")` | Table name as a string | **No direct type edge to inventory from the table name alone** |

The final column refers to **type references visible from the annotation under consideration itself**. A class may still create the same edge via fields, parameters, return types, inheritance, calls, or other declarations. Also distinguish "having an edge" from "valid edge": Spring Modulith also checks the API B allows to be used, cycles, and `allowedDependencies`.

### 2.1. Using an Annotation Defined by Module B

The `inventory` module exposes an annotation in its root package:

```java
// inventory/InventoryFeature.java
package com.example.shop.inventory;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface InventoryFeature {}
```

The `orders` module uses that annotation:

```java
// orders/internal/InventoryAwareOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.inventory.InventoryFeature;

@InventoryFeature
class InventoryAwareOrderService {}
```

This is a **type dependency** `orders → inventory`, even though `InventoryAwareOrderService` calls no methods and the annotation is purely a marker. In this example, `InventoryFeature` belongs to B's default API, so using it may be valid if the dependency policy permits it.

If you replace it with an annotation in `inventory.internal`, A directly references B's internals. `public` in Java only governs language-level accessibility; it does not automatically turn a type in an internal package into a Spring Modulith API.

### 2.2. Framework Annotation Whose Value Points to B

A framework annotation **does not by itself create an edge to business module B**. However, the type value passed into that annotation can create an edge:

```java
// orders/internal/OrdersConfiguration.java
package com.example.shop.orders.internal;

import com.example.shop.inventory.internal.InventoryPersistenceConfiguration;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;

@Configuration
@Import(InventoryPersistenceConfiguration.class)
class OrdersConfiguration {}
```

Here:

1. `@Configuration` and `@Import` are both Spring Framework types, not part of the `inventory` module.
2. The value `InventoryPersistenceConfiguration.class` **is a reference to a class in `inventory`**.
3. Because the target class resides in `inventory.internal`, this configuration crosses module B's API if that package is not exposed.

What is easy to miss is that `OrdersConfiguration` **has no field, constructor, or method accepting a type from B**. If you only inspect method signatures, the dependency created by the annotation will be overlooked.

This is also a design issue: the `orders` module is tightly coupling itself to `inventory`'s internal persistence configuration. The proper approach is usually for the `inventory` module to own its persistence configuration itself and expose the required business contract for `orders`, letting Spring inject via that contract.

### 2.3. Annotations with Multiple Type Values or Nested Types

Example with `@EntityScan`:

```java
// Standalone illustrative example inside the orders module
@org.springframework.boot.autoconfigure.domain.EntityScan(
    basePackageClasses = {
        com.example.shop.inventory.internal.InventoryEntity.class
    }
)
class OrdersJpaConfiguration {}
```

`basePackageClasses` has type `Class<?>[]`; each element like `InventoryEntity.class` is a type reference. Being nested inside an annotation array does not eliminate the dependency.

Similarly, when an annotation uses an enum, nested annotations, or multiple classes in `@Import({A.class, B.class})`, check which module owns the types declared in those values. A value appearing deep inside metadata does not mean it is invisible to bytecode analysis.

## 3. String Metadata Is Not Equivalent to Java Type References

Consider two variants with nearly identical configuration intent:

```java
// Actual class reference in the annotation
@org.springframework.boot.autoconfigure.condition.ConditionalOnClass(
    value = com.example.shop.inventory.InventoryFeature.class
)
class TypedCondition {}
```

```java
// Class name as a string
@org.springframework.boot.autoconfigure.condition.ConditionalOnClass(
    name = "com.example.shop.inventory.InventoryFeature"
)
class NamedCondition {}
```

The first variant embeds the `InventoryFeature` type directly in the annotation value. The second variant holds the class name as a string. **A string should not be treated as a static type dependency edge** merely because its value looks like a package name.

However, both can affect how Spring instantiates beans. `name = "..."` is not a "trick" to legitimize A reaching deep into B's internals. Using strings also carries the risk of typos or class renames without compiler warnings.

Similar examples:

- `@Qualifier("inventoryService")`: specifies a bean name/qualifier; does not prove the annotated class has a type reference to the `inventory` module.
- `@Table(name = "inventory_stock")` or `@Query("select ...")`: database-related metadata may create real data coupling, but does not necessarily appear as a **Java type** edge between two application modules.
- `@RequestMapping("/inventory/stock")`: declaring a route via string does not by itself indicate which module owns the HTTP handler class or whether it uses an API type from the `inventory` module.

**Important limitation:** `ApplicationModules.verify()` is used to verify Java structural relationships visible to Spring Modulith/ArchUnit. It does not prove that every configuration string, HTTP path, topic name, query, reflection call, or cross-table database access respects business boundaries. Those cases require integration tests and additional rules if the project wants to enforce them.

## 4. Meta-Annotations: Tracing Where the Reference Actually Lives

Spring frequently uses *composed annotations*: an annotation defined using other annotations. Suppose a `common` module (a hypothetical application module) declares:

```java
// common/EnableInventoryPersistence.java
package com.example.shop.common;

import com.example.shop.inventory.internal.InventoryPersistenceConfiguration;
import org.springframework.context.annotation.Import;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Import(InventoryPersistenceConfiguration.class)
public @interface EnableInventoryPersistence {}
```

Then `orders` uses:

```java
// orders/internal/OrdersConfiguration.java
package com.example.shop.orders.internal;

import com.example.shop.common.EnableInventoryPersistence;

@EnableInventoryPersistence
class OrdersConfiguration {}
```

Distinguish the two:

- In **`orders` code**, the direct reference from `@EnableInventoryPersistence` is to the annotation type belonging to `common`.
- In **the annotation declaration in `common`**, `@Import(InventoryPersistenceConfiguration.class)` creates a direct reference `common → inventory`.
- When Spring processes the meta-annotation, the runtime mechanism can pull `inventory`'s configuration into the application. That is a runtime effect requiring additional verification.

```mermaid
flowchart LR
    O[orders] -->|uses @EnableInventoryPersistence| C[common]
    C -->|@Import class token| I[inventory]
```

The graph above depicts **where type dependencies are declared**; you must not automatically infer a **direct edge** `orders → inventory` just because an intermediate annotation later loads configuration at runtime. Each specific edge must be verified from the compiled code and how the analyzer detects modules.

Meta-annotations also explain why a "harmless-looking" annotation can trigger complex framework effects. During review, inspect the **annotation definition** if it is project-owned, rather than looking only at the usage line.

## 5. Do Not Confuse Policy Annotations with Actual Dependency Edges

Spring Modulith uses metadata to **describe boundaries**, but those declarations do not by themselves create a business API usage relationship.

### 5.1. `@ApplicationModule(allowedDependencies = ...)` Is a Policy

```java
// orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

Meaning: if code in `orders` actually references another application module, the edges must satisfy the allowed module set, such as `inventory`, and must still respect the target module's exposed API. The value `"inventory"` is only a **module identifier in the policy**. That string value itself does not create an actual `orders → inventory` edge.

Thus, a configuration permitting `inventory` can still be valid even if `orders` currently uses no types from `inventory`. Conversely, if `orders` imports an internal class of `inventory`, listing `"inventory"` in `allowedDependencies` does not legitimize accessing internals.

### 5.2. `@NamedInterface` Exposes a Subset of the API

If the `inventory` module wants to selectively expose event types in `inventory.events`:

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

The `orders` module can restrict its dependency to this part of the API:

```java
// orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.orders;
```

`inventory::events` is the syntax designating **the `events` named interface of module `inventory`**. This expresses the permitted dependency contract; if no code uses a type from `inventory.events` yet, no actual dependency edge exists solely from that string.

To form an edge, `orders` might have a listener:

```java
// inventory/events/StockAdjusted.java
package com.example.shop.inventory.events;

public record StockAdjusted(String sku, int newQuantity) {}
```

```java
// orders/internal/StockChangeHandler.java
package com.example.shop.orders.internal;

import com.example.shop.inventory.events.StockAdjusted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class StockChangeHandler {
    @EventListener
    void on(StockAdjusted event) {
        // React to inventory change.
    }
}
```

Here, **the `StockAdjusted` parameter** creates the `orders → inventory` edge and matches against `inventory::events`. `@EventListener` comes from Spring; using that annotation alone does not create an edge to `inventory`. Conversely, the runtime event flow goes from `inventory` (publisher) to `orders` (consumer). **Event flow direction and type reference direction do not necessarily match.**

### 5.3. `@ApplicationModuleTest` Scopes a Test

Example of a test placed in a package belonging to the `orders` module:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {
    @Test
    void startsWithDirectDependencies() {
        // Add business/wiring assertions as needed.
    }
}
```

The `DIRECT_DEPENDENCIES` metadata instructs the test context to also bootstrap direct dependency modules according to the Spring Modulith model. This annotation **does not mean `orders`'s production code itself just gained an edge to a module named "direct dependencies"**. The test class belongs to test scope; never infer the application code's dependency graph solely from an annotation placed under `src/test/java`.

Module tests can confirm Spring wiring, events, transactions, or database interactions under the test setup, but their purpose differs from structural verification via `ApplicationModules.verify()`.

## 6. Detection Mechanics and Limits of Bytecode Analysis

In Java, annotations have a metadata retention policy (*retention*):

| Retention | What happens at compile time | Verification note |
| --- | --- | --- |
| `RetentionPolicy.RUNTIME` | Metadata is present in `.class` and readable via reflection | Spring typically needs this level to process annotations at runtime; bytecode analyzers can read it too |
| `RetentionPolicy.CLASS` | Metadata is present in `.class`, not guaranteed to be exposed via runtime reflection | Bytecode-reading tools can still inspect the stored information |
| `RetentionPolicy.SOURCE` | Annotation metadata is not retained in `.class` | Do not assume a bytecode-only verifier will directly see this annotation |

Spring Modulith uses an ArchUnit-based structural analysis engine for many verification rules. Relationships leaving traces in bytecode, such as retained annotation types and `Class` values, are important data sources. However, **accurate detection of each kind of metadata also depends on the generated bytecode, the scope of imported classes, and the library version**.

Several cases to watch out for:

1. **Annotation processors** can generate additional classes or wiring. Verification must run against the compiled output containing the classes to analyze, while understanding which code was tool-generated.
2. **Class-name strings, XML/YAML configuration, reflection, and dynamic proxies** can cause runtime effects that cannot be fully deduced from static Java type dependencies.
3. **Meta-annotations** can pull in configuration through another annotation; inspect which module owns each annotation and referenced class, rather than inferring a direct Java edge from runtime behavior.
4. **Annotations in test code** may lie outside the application class scope analyzed by `ApplicationModules.of(...)` under default settings.

Therefore, when encountering a suspicious case, read the actual violation message from `verify()` and cross-check the dependency location in source/bytecode. If you need to be certain the tool catches a tricky case such as a `SOURCE`-retention annotation or processor-generated metadata, add a small verification test using your project's exact library version.

## 7. Verifying Boundaries with `ApplicationModules.verify()`

Place a JUnit test in the application module root:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesDependenciesBetweenApplicationModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` evaluates the applicable architectural rules, including:

- Dependencies between application modules do not form cycles.
- Modules do not access internals of other modules outside published APIs.
- Modules declaring `allowedDependencies` adhere to their permitted dependency set.

Suppose `orders` has `allowedDependencies = "inventory::events"` and someone adds:

```java
// In a class belonging to orders
@org.springframework.context.annotation.Import(
    com.example.shop.inventory.internal.InventoryPersistenceConfiguration.class
)
class AccidentalInventoryImport {}
```

The `orders → inventory` edge here touches an **internal package**, not the `events` named interface. The structural verifier has grounds to report a boundary violation, even if the class is never invoked in a business test.

A useful CI quality gate flow:

```text
Commit / Pull request
    ↓
Compile Java code, including generated code if any
    ↓
Run JUnit ModularityTests → ApplicationModules.verify()
    ↓
Run relevant unit tests, @ApplicationModuleTest, and integration tests
    ↓
Allow merge only when all required steps PASS
```

No special CI configuration is needed specifically for `verify()` if it is already a JUnit test picked up by the project's test task. However, make sure the CI job actually runs this test class; running a build command that skips tests will not provide an architectural quality gate.

## 8. Reviewing Annotations and Metadata in a Pull Request

When a change adds an annotation or modifies annotation values, you can use the following checklist:

| Question | Purpose |
| --- | --- |
| **Which package/module defines this annotation?** | Find dependencies on annotation types in other modules |
| **Do attributes contain `SomeType.class`, enums, or nested annotations?** | Find type dependencies through metadata values |
| **Are only strings used for class, bean, table, route, or topic names?** | Distinguish runtime risks from static type edges |
| **Does the referenced type belong to an API/named interface of the target module?** | Detect access to internal packages |
| **Does `allowedDependencies` permit that module/interface?** | Cross-check against architectural policy |
| **Does the annotation involve meta-annotations or code-generating processors?** | Check whether references or runtime behavior are introduced elsewhere |
| **Could a cycle A → B → A arise?** | Verify dependency direction after the change |
| **Have both structural tests and corresponding integration tests been run?** | Prevent both architectural violations and runtime failures |

When a fix is needed, **move the required contract into the target module's public API**, **expose a named interface** when appropriate, or **transfer configuration ownership** to the module that actually manages the resource. Avoid turning class names into strings just to hide references to internal packages: doing so may prevent `verify()` from seeing a static type edge, while actual coupling and regression risk remain.

## 9. Quick Identification Exercise

Suppose:

- `inventory.api.InventoryEvent` belongs to the named interface `inventory::api`.
- `inventory.internal.InventoryEntity` is an unexposed internal class.
- `orders` only declares `allowedDependencies = "inventory::api"`.
- Spring annotations in the example come from external libraries outside the application's application modules.

Analyze each declaration in a class belonging to `orders`:

| Declaration | Assessment |
| --- | --- |
| `@EventListener` on a method with parameter `InventoryEvent` | **Has** an `orders → inventory` edge due to **the method parameter**; can be valid under `inventory::api` |
| `@Import(InventoryEntity.class)` | **Has** an edge via the annotation value; **violates** internal boundaries |
| `@ConditionalOnClass(name = "com.example.shop.inventory.internal.InventoryEntity")` | **Does not infer a direct type edge** from the string alone; carries runtime coupling risk |
| `@Qualifier("inventoryEntityManager")` | Insufficient basis to conclude a type edge to the `inventory` module |
| `@ApplicationModule(allowedDependencies = "inventory::api")` | An allow **policy**; by itself does not prove an actual dependency edge exists |
| `@InventoryFeature`, if this annotation lives in the `inventory` root package | **Has** an edge to the annotation type; may violate the list that only permits `inventory::api` |

**Inference scenario:** A developer removes the `InventoryEvent` parameter from the listener method while keeping `@Import(InventoryEntity.class)`. Is the `orders → inventory` dependency gone? **No.** The `Class` value inside `@Import` still maintains a type edge from `orders` to `inventory`, and the referenced type still belongs to forbidden internals.

**Key takeaway:** Annotations are Java code with types and metadata, so they can create architectural dependencies even when absent from fields or method signatures. However, **string metadata and policy declarations** must not be conflated with actual type dependency edges. Recognizing these three cases helps you interpret `ApplicationModules.verify()` results accurately, design clear module boundaries, and set up effective quality gates in CI.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ArchUnit User Guide — Dependencies and Dependency Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [Java SE — RetentionPolicy](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/annotation/RetentionPolicy.html)
