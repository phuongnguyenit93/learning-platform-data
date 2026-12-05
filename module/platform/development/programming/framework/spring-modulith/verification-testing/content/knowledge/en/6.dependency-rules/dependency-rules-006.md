# Hidden Dependencies via Reflection and Configuration

In a **Spring Modulith** application, two application modules can become coupled even when the Java code of the first module **never imports, declares a parameter for, or directly calls a type** from the second module. For example, the `orders` module reads a class name from `application.yml` and uses `Class.forName(...)` to load a class in `inventory.internal`. That dependency on an internal class only becomes apparent at runtime. Static architecture verification may still pass if there is no other Java type reference to detect.

The lesson **"Hidden Dependencies via Reflection and Configuration"** belongs to the **Dependency rules** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module's goal is verifying architectural boundaries via `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing, and setting up CI quality gates to prevent invalid dependencies and regressions. Here we clarify **what the structural verification tool can see and what must be checked through complementary measures**.

## 1. Distinguishing Static Dependencies from Hidden Dependencies

Suppose `orders` needs to check stock from `inventory`:

| Usage in `orders` | Dependency signal | Verifiability |
| --- | --- | --- |
| `private final StockLookup lookup;` with `StockLookup` in `inventory` | Direct Java type reference | `ApplicationModules`/ArchUnit has type information to analyze |
| `InventoryStockService.check(sku)` with class in `inventory` | Direct Java call | Type/invocation relationship exists in bytecode |
| `Class.forName("com.example.shop.inventory.internal.LegacyStockProbe")` | Type name inside a **string** | Cannot infer a Java type edge to `LegacyStockProbe` by default from the string alone |
| `application.yml` specifying a class name in `inventory.internal` | Metadata outside Java source code | Requires configuration and runtime behavior checks |
| `applicationContext.getBean("inventoryStockLookup")` | Bean name as a string | May couple to another module's bean; insufficient target type information |
| `@Query("select ... from inventory_stock")` | Table reference via query string | May create data dependency; does not itself create a Java type edge to `inventory` |

**Actual business-architecture dependency edges** and **edges recognized by the Java structural analyzer** do not always coincide. A module can use another module's functionality through dynamic lookup, bean names, or configuration without an explicit static type reference.

```mermaid
flowchart LR
    A[orders] -->|"import StockLookup"| B[inventory]
    C[orders - reflection] -.->|"class name / runtime configuration"| D[inventory.internal]
```

The solid arrow represents a type dependency observable via structural analysis. The dashed arrow represents a runtime relationship resolved by name or metadata. The diagram **does not assert that Spring Modulith will automatically find and forbid every dashed arrow**.

## 2. How Reflection Obscures the Target Type

With default module detection, direct sub-packages beneath the Spring Boot application's root package are treated as application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderStockService.java
│   └── internal
│       └── ReflectiveStockGateway.java
└── inventory
    ├── StockLookup.java
    └── internal
        └── LegacyStockProbe.java
```

`orders` and `inventory` are two sibling application modules. `inventory.internal` is internal to `inventory` under the standard closed-module model; `public` in Java does not automatically expose classes there as a Spring Modulith API.

### 2.1. A Class Inside Module B's Internals

Suppose `inventory` has a legacy class for stock lookup:

```java
// com/example/shop/inventory/internal/LegacyStockProbe.java
package com.example.shop.inventory.internal;

public final class LegacyStockProbe {

    private LegacyStockProbe() {}

    public static boolean available(String sku) {
        // Fixed sample data for illustration, not real inventory logic.
        return "SKU-001".equals(sku);
    }
}
```

This is a `public` type inside an **internal package**. The `orders` module should not know about or directly call it if `inventory.internal` has not been exposed.

### 2.2. Module A Loads the Class by Name

Instead of importing the class, `orders` uses reflection:

```java
// com/example/shop/orders/internal/ReflectiveStockGateway.java
package com.example.shop.orders.internal;

import java.lang.reflect.Method;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class ReflectiveStockGateway {

    private final String implementationClassName;

    public ReflectiveStockGateway(
            @Value("${orders.stock-probe-class}") String implementationClassName) {
        this.implementationClassName = implementationClassName;
    }

    public boolean available(String sku) throws ReflectiveOperationException {
        Class<?> target = Class.forName(implementationClassName);
        Method method = target.getMethod("available", String.class);
        Object result = method.invoke(null, sku);
        return (Boolean) result;
    }
}
```

In `application.yml`:

```yaml
orders:
  stock-probe-class: com.example.shop.inventory.internal.LegacyStockProbe
```

What happens at runtime:

1. Spring injects the `orders.stock-probe-class` value into `ReflectiveStockGateway`.
2. `Class.forName(...)` looks up the class with that name on the classpath.
3. `getMethod(...)` finds the `public static boolean available(String)` method.
4. `invoke(null, sku)` invokes the static method; the result is cast to `Boolean`.

In the Java code belonging to `orders`, **there is no direct reference to the `LegacyStockProbe` type**. The full class name string lives in `application.yml`. Consequently, static type dependency verification alone cannot guarantee detection of this runtime relationship.

The code above is only an **illustration of architectural risk**, not a recommended design choice. It lacks type checks on the result, tightly couples to the method name, and class-name errors may only surface at runtime. In real applications, runtime failures can also come from `ClassNotFoundException`, `NoSuchMethodException`, `IllegalAccessException`, `InvocationTargetException`, or classloader/module-path configuration issues.

> **Important:** `Class.forName(...)` **does not automatically bypass all JVM access controls**. The example above uses a `public` class and method on a standard classpath; the Java module system, reflection permissions, or native images may impose additional constraints. The architectural issue to recognize is that **dynamic lookup hides the target type name from static Java reference declarations**.

## 3. How Does `SomeType.class` Differ from `Class.forName("...")`?

Two statements can both return a `Class<?>` object:

```java
// Direct type reference:
Class<?> direct = com.example.shop.inventory.internal.LegacyStockProbe.class;

// Dynamic lookup by name:
Class<?> dynamic = Class.forName(
        "com.example.shop.inventory.internal.LegacyStockProbe"
);
```

**The first line** mentions `LegacyStockProbe` as a **Java type** in source/bytecode. It is a candidate for the structural analyzer to identify an `orders → inventory` edge, and can violate boundaries if the class resides in `inventory.internal`.

**The second line** merely supplies a **character string** to a lookup function. Even if a human reader recognizes the package name, a type-based dependency analyzer cannot by default assert that the string is the name of a class that will actually be loaded. The value could be constructed dynamically, vary by environment, or never be used at runtime.

Similarly:

| Declaration | Assessment |
| --- | --- |
| `@Import(InventoryConfiguration.class)` | Contains a class literal with a type reference to the target class |
| `@ConditionalOnClass(value = LegacyStockProbe.class)` | Contains a class literal with a type reference |
| `@ConditionalOnClass(name = "com.example.shop.inventory.internal.LegacyStockProbe")` | Contains a class name as a string; cannot infer a direct type edge from the string alone |
| `Class.forName(configuredTypeName)` | Type name only known at runtime |
| `MethodHandles.lookup().findStatic(target, method, methodType)` | Can perform dynamic lookup; visibility depends on the declared types/values |

Annotations, class literals, and string metadata follow different processing rules. Neither assume **all annotations are invisible** nor assume **every class-name string is caught by `verify()`**.

## 4. Hidden Dependencies via Spring Bean Names and Configuration

Reflection is not the only path by which A comes to know B dynamically. Spring also supports bean lookup by name and environment-driven configuration.

### 4.1. Looking Up a Bean by Name

```java
// Illustration in the orders module
package com.example.shop.orders;

import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class OrderBeanBridge {

    private final ApplicationContext context;

    public OrderBeanBridge(ApplicationContext context) {
        this.context = context;
    }

    public Object lookupInventoryBean() {
        return context.getBean("inventoryStockLookup");
    }
}
```

`ApplicationContext` is a Spring Framework type; `"inventoryStockLookup"` is a **bean name**, whose owning application module is undetermined at static analysis time. At runtime, however, a bean with that name may be registered by `inventory`. Changing the bean name, component-scan scope, or active profile can break `orders`'s code even with zero imports of any concrete `inventory` class.

Also pay attention to `@Qualifier("inventoryStockLookup")`: string metadata can constrain runtime injection. If the constructor simultaneously declares a parameter of type `inventory.StockLookup`, then **the parameter type itself** still creates a static dependency edge; do not assume `@Qualifier` ever hides the entire edge.

### 4.2. Beans Declared via Configuration

Mechanisms like `application.yml`, XML configuration, profiles, SpEL, or implementation names in `@ConfigurationProperties` can determine which class/bean is used at runtime. For example:

```yaml
orders:
  stock:
    implementation: com.example.shop.inventory.internal.LegacyStockProbe
```

This is **a configuration string**, not yet a Java call to `LegacyStockProbe`. If a factory reads it and uses reflection, then a runtime dependency on the internal class emerges. If the application never uses this value, the string may have no effect at all. To know the outcome, you must inspect **how the configuration is consumed**.

SpEL can also reference type names:

```java
// Conceptual example of a runtime expression, should not be used to bypass module boundary:
@org.springframework.beans.factory.annotation.Value(
    "#{T(com.example.shop.inventory.internal.LegacyStockProbe).available('SKU-001')}"
)
private boolean stockAvailable;
```

The `T(...)` expression is evaluated by Spring at runtime. It can create a dependency on a type in another module while the Java code outside the annotation stores only **an expression string**. During code review, inspect the expression contents and when it is evaluated.

### 4.3. Dependencies via Resource Names, Events, and Data

The following strings can create system coupling:

```java
// Illustrative code in orders; not a Java type call to inventory.
String sql = "select quantity from inventory_stock where sku = ?";
String eventTopic = "inventory.stock-adjusted";
String resourceName = "classpath:inventory/default-stock.json";
```

| Name kind | Potential dependency | Complementary testing |
| --- | --- | --- |
| Table `inventory_stock` | A accesses data owned by B | Integration tests with schema/database and data-ownership review |
| Topic `inventory.stock-adjusted` | A expects an event/message contract published by B | Tests for publishing/consuming events, payload, and error handling |
| Resource `inventory/default-stock.json` | A reads data packaged with B | Configuration/classpath tests and resource ownership rules |
| Bean name `inventoryStockLookup` | A depends on B's DI configuration | Spring context tests and bean wiring checks |

These relationships **can be valid when designed as formal integration contracts**. What is wrong is letting A implicitly access B's internal details without a contract, tests, and corresponding guardrails.

## 5. What Does `ApplicationModules.verify()` Verify, and What Does It Miss?

Spring Modulith models application modules from the application's structure. `ApplicationModules.verify()` uses that architectural information to check applicable rules such as:

1. **No dependency cycles** between application modules.
2. **No accessing internal types** of other modules outside published APIs/named interfaces.
3. **Respecting `allowedDependencies`** if a module declares dependency restrictions.

Example JUnit test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

These checks rely heavily on **Java type/bytecode** relationships recognized by Spring Modulith and ArchUnit. Thus, if `orders` writes:

```java
import com.example.shop.inventory.internal.LegacyStockProbe;

boolean hasStock = LegacyStockProbe.available("SKU-001");
```

there is a clear direct reference `orders → inventory` to an **internal package**. Yet when rewritten as `Class.forName(nameFromConfig)`, detecting **a call to the reflection API** does not mean the tool knows which **target class** actually belongs to `inventory`.

**Do not conclude:** "`verify()` passed, so all reflection, bean lookups, database queries, and configuration definitely obey boundaries." The only supported conclusion is that **the architectural rules that ran found no violations within the scope of information and rules they analyze**.

Conversely, using reflection does not guarantee passing verification either. If A still has a field, annotation, class literal, generic, or method call directly referencing type B, the tool can detect that edge. **Multiple sources of dependency can coexist in the same class.**

## 6. Why Is `@ApplicationModuleTest` a Complementary Test Layer?

`@ApplicationModuleTest` lets you bootstrap a **module-scoped Spring application context** to confirm behavior and integration. Common bootstrap modes:

| Mode | Intended scope | Value when investigating hidden dependencies |
| --- | --- | --- |
| `STANDALONE` | The tested module | Can surface undeclared needs for beans from other modules not modeled |
| `DIRECT_DEPENDENCIES` | Current module and its direct dependencies | Used to test integration with dependencies already recognized by the model |
| `ALL_DEPENDENCIES` | Current module and its dependency tree according to the model | Useful for broader integration testing along the dependency graph |

A test inside the `orders` module:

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
    void startsWithModeledDirectDependencies() {
        // Add assertions for bean wiring, configuration, or relevant business logic.
    }
}
```

**Two limitations to understand accurately:**

- Scoping a Spring context to a module **does not remove other modules' classes from the JVM classpath**. A `Class.forName(...)` call can still load classes from a "non-bootstrapped" module. Hence, context startup alone is not enough to catch every hidden coupling.
- If a hidden configuration requires a bean from B while the test only bootstraps A, the test **may** fail due to a missing bean. In that case, investigate the root cause instead of immediately widening the test with `ALL_DEPENDENCIES`; widening may mask a design problem.

To verify real functionality, add observable assertions: which beans are registered, whether transactions commit, whether events are received, whether data changes properly, and which configuration profile is active. A `contextLoads` test only checks that Spring starts under test conditions; it does not verify every dynamic path.

## 7. Turning Hidden Dependencies into Published Contracts

If `orders`'s business logic genuinely needs to check stock, a clean design is for `inventory` to own a **public interface**, while the implementation stays internal.

### 7.1. Module B Exposes the API

```java
// com/example/shop/inventory/StockLookup.java
package com.example.shop.inventory;

public interface StockLookup {
    boolean inStock(String sku);
}
```

A bean inside `inventory` provides the implementation:

```java
// com/example/shop/inventory/internal/DefaultStockLookup.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockLookup;
import org.springframework.stereotype.Component;

@Component
class DefaultStockLookup implements StockLookup {

    @Override
    public boolean inStock(String sku) {
        // Simple example; real business logic can call a repository.
        return "SKU-001".equals(sku);
    }
}
```

### 7.2. Module A Depends on the Contract

```java
// com/example/shop/orders/OrderStockService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockLookup;
import org.springframework.stereotype.Service;

@Service
public class OrderStockService {

    private final StockLookup stockLookup;

    public OrderStockService(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    public boolean canOrder(String sku) {
        return stockLookup.inStock(sku);
    }
}
```

Now `orders` has an **explicit** Java type dependency `orders → inventory` via `StockLookup`. There is no need to know `DefaultStockLookup` or bean names, and no need for reflection. `inventory.internal` stays protected. If you want to explicitly state the allowed dependency set:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

The string `"inventory"` here is the **allow policy**, while the `StockLookup` field/constructor creates the actual dependency. If `orders` later begins using a type from the `payments` module or accesses `inventory.internal`, `verify()` has a basis to detect the violation among the Java relationships it analyzes.

Sometimes B wants to expose only a specific package; it can use `@NamedInterface` and `allowedDependencies = "inventory::api"`. Place types in the exposed package and declare interface names consistently, rather than abusing this feature to expose internal implementations.

## 8. Testing Aligned with Reflection, Event, and Data Risks

Not every hidden dependency can be solved solely with DI. A project may require dynamic plugins, service discovery, legacy system integration, or deployment-time configurable wiring. In such cases, **specific contract testing and governance** are needed.

### 8.1. Testing Reflection Configuration

For the `orders.stock-probe-class` mechanism at the start of the lesson, write tests under **realistic configuration profiles** to verify:

- Required properties have values and the target type can be loaded.
- The target type has a method with the exact expected name, parameters, and return type.
- Return values can be safely converted.
- Configuration only allows implementations that are approved or registered via a public extension point.
- Missing class, signature mismatch, or access errors are reported early with diagnosable messages.

The reflection contract can be verified directly with a unit test:

```java
// Example testing the reflection path directly, not testing module rules.
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class ConfiguredStockProbeTests {

    @Test
    void configuredProbeHasExpectedMethod() throws Exception {
        Class<?> type = Class.forName(
            "com.example.shop.inventory.internal.LegacyStockProbe"
        );
        Method available = type.getMethod("available", String.class);

        assertEquals(boolean.class, available.getReturnType());
        assertEquals(true, available.invoke(null, "SKU-001"));
    }
}
```

This test proves that a specific class name/invocation **works on the test classpath**. It does not make `orders` accessing `inventory.internal` a valid design. In practice, prefer a public API/plugin interface, and verify that dynamic implementations conform to that contract.

### 8.2. Testing Events and Data with Clear Contracts

If `orders` subscribes to a topic by string or directly queries `inventory`'s table, Java type quality gates are insufficient:

- For **events**: test that the producer publishes the right event, the consumer receives the right payload, idempotency/retry behavior, and what happens when a listener fails. When using Spring application events, `@ApplicationModuleTest` combined with Spring Modulith's event-testing utilities can help verify events within module scope.
- For **databases**: test repositories, migrations/schemas, and transactions; evaluate whether querying another module's table violates data ownership. A SQL string query can cross boundaries without referencing any Java type in B.
- For **environment configuration**: run tests with deployment-relevant profiles. Valid values in `application-test.yml` do not prove `application-prod.yml` is also valid.

These tests **complement** `ApplicationModules.verify()`. No single test covers all type dependencies, runtime behavior, configuration, schemas, and external systems.

## 9. Adding Rules for Reflection Usage in CI

Beyond `ApplicationModules.verify()`, if a project wants to restrict reflection APIs that endanger boundaries, you can write **additional ArchUnit rules**. For example, an internal policy forbids `orders` from directly calling the `Class.forName(String)` overload:

```java
package com.example.shop;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ReflectionPolicyTests {

    @Test
    void ordersDoesNotUseClassForNameByString() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.example.shop");

        noClasses()
                .that().resideInAPackage("..orders..")
                .should().callMethod(Class.class, "forName", String.class)
                .check(classes);
    }
}
```

This is an **illustrative policy rule**, not a default Spring Modulith rule. It only targets one invocation pattern `Class.forName(String)` in imported classes under the `orders` package. It does not automatically forbid `ClassLoader.loadClass(...)`, `MethodHandles`, bean lookup by name, SpEL, or strings in YAML. There are also legitimate uses of reflection (serialization, frameworks, plugins), so the policy must fit the project's architecture.

If hidden dependencies stem from **configuration**, add configuration validation via allowlists/registries, per-profile bootstrap tests, or policy checks on config resources. Simply running a regex for the word `inventory` across files is insufficient: a name inside a log message or comment is not necessarily a dependency, whereas a class name assembled from multiple strings will be missed by a naive regex.

A CI quality gate can be organized as:

```text
Commit / Pull request
    |
    v
Build and compile classes
    |
    v
JUnit ModularityTests              -> ApplicationModules.verify()
    |
    v
ArchUnit rule for reflection       -> Dynamic lookup APIs restricted
    |
    v
Configuration/profile check        -> Valid class, bean, topic, schema names
    |
    v
@ApplicationModuleTest             -> Bean wiring and per-module behavior
    |
    v
Integration tests                  -> Events, database, external systems
    |
    v
Merge when all required quality gates PASS
```

These steps must be configured to actually run in CI, not bypassed by `skipTests` or test filters. Integration tests depending on databases/brokers should use reproducible test environments so results are not tied to an individual machine.

## 10. Designing Dynamic Plugins While Preserving Boundaries

Reflection has legitimate use cases, such as loading plugins from configuration. To avoid depending on B's internal classes, design a **clear contract**, then register implementations against that contract:

| Option | Dependency direction / characteristics | When appropriate |
| --- | --- | --- |
| A calls `B.internal.LegacyStockProbe` via reflection | Has runtime coupling to B's internal implementation but hard to detect via type dependencies | Should be removed when used merely to dodge the API |
| A injects public `B.StockLookup` | Has static edge `A → B`, easy to verify | Stable business contract, using Spring DI |
| A uses a `Map<String, StockLookup>` registry exposed by B | A depends on the public interface; name only selects the matching implementation | Need runtime strategy selection |
| A uses `ServiceLoader` via a shared interface | Type relationship to published interface; implementations discovered dynamically | Extension plugins outside Spring bean initialization |
| A receives raw `Object` or class FQN from YAML and uses reflection | Weak type safety, late errors | Only when special compatibility demands it and tests/constraints are tight |

If choosing a registry, verify that each name maps to an implementation of the public interface without leaking internal class names across module boundaries. If using `ServiceLoader`, manage classpath/module path, provider registration, and test deployed plugins; the loader mechanism itself does not replace contract ownership rules.

**Note on native images:** In AOT/GraalVM compilation environments, reflection may require registering appropriate reflection hints or metadata. A class lookup that runs on a standard JVM is not guaranteed to work in a native image. This is one more reason to avoid unnecessary reflection paths and test against the actual target deployment style.

## 11. Investigation Workflow When `verify()` Passes Yet Systems Are Still Coupled Improperly

Suppose `orders` breaks when `inventory`'s internals change, even though `ApplicationModules.verify()` passes:

1. **Identify the runtime failure point**: does the stack trace report `ClassNotFoundException`, missing bean, missing table, or listener error? Record the active profile and runtime configuration.
2. **Locate where the dynamic name is resolved**: `Class.forName`, `ClassLoader.loadClass`, `getBean(String)`, `@Qualifier`, `@Value`, SpEL, SQL queries, topics, or configured endpoints.
3. **Identify the owner**: which module owns the class/bean/table/topic? Is it a public API/contract?
4. **Redraw the actual edge**: which module consumes whose resource, whether by Java type or by runtime name?
5. **Evaluate the fix**: move to a valid interface/named interface, define a message/data contract, or retain the dynamic mechanism while applying an allowlist, registry, and configuration tests.
6. **Add regression tests**: keep `verify()` to guard static edges and add tests targeting the exact dynamic mechanism that caused the failure.

Never treat replacing `import B.internal.SomeType` with `Class.forName("B.internal.SomeType")` as an architectural fix. That may only make the dependency **harder to detect**, while class A still needs to know B's internal implementation to function.

## 12. Exercises and Answers

Suppose `orders` is only permitted to use `inventory`'s public API; `inventory.internal.LegacyStockProbe` is not exposed:

| Scenario in `orders` | Conclusion to state |
| --- | --- |
| `LegacyStockProbe.available("SKU-001")` with internal type import | Direct Java reference `orders → inventory`, boundary violation |
| `Class.forName("com.example.shop.inventory.internal.LegacyStockProbe")` | Intended runtime dependency on an internal class; `verify()` must not be assumed to detect the target from the string alone |
| `Class.forName(targetFromApplicationYml)` | Target only known from configuration/runtime; requires profile tests and value control |
| `@Import(LegacyStockProbe.class)` | Contains a class literal referencing an internal type |
| `context.getBean("inventoryStockLookup")` | Coupling by bean name; target type cannot be deduced from the string alone |
| `InventoryStockLookup lookup` with interface in `inventory`'s API | Type edge `orders → inventory`, potentially valid |
| `@Query("select * from inventory_stock")` | Data dependency risk; verify schema ownership and integration tests |

**Question 1:** Why can `ApplicationModules.of(ShopApplication.class).verify()` pass when `orders` still calls an internal class of `inventory` via a configured name?

**Answer:** Because dynamic lookup uses strings. The structural verifier may see a call to the reflection API without necessarily knowing which target class is loaded at runtime. A passing test does not assert that all configuration relationships are controlled.

**Question 2:** Does running `@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` always catch `Class.forName(...)` targeting an undeclared module?

**Answer:** No. Bootstrap scoping primarily governs the Spring context; other classes may still reside on the JVM classpath. If the dynamic path executes and configuration is wrong, the test may fail; otherwise, it may pass despite the hidden coupling.

**Question 3:** Can you keep dynamic plugins while still maintaining architectural control?

**Answer:** Yes. Define a public interface/contract, registry, or `ServiceLoader` against the contract, restrict permitted implementations, test lookup/configuration, and keep the `verify()` quality gate for static Java dependencies.

**Question 4:** If reflection is replaced by constructor injection of `inventory.StockLookup`, does the `orders → inventory` edge disappear?

**Answer:** No. The edge becomes **explicit and verifiable** through the `StockLookup` type owned by B. The value of the change is eliminating reliance on internal class names and catching errors earlier.

Core takeaway: **a hidden dependency does not mean no dependency**. `ApplicationModules.verify()` protects boundaries through the architectural relationships it recognizes; reflection, configuration strings, bean lookups, data queries, and event integration require additional contracts and runtime tests. Combining structural analysis, module tests, integration tests, and CI quality gates reduces regressions as a Spring Modulith system evolves.

## References

- [Spring Modulith — Fundamentals: Application Modules, APIs, Named Interfaces and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [Java SE — Reflection API: Class.forName](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Class.html#forName(java.lang.String))
- [Spring Framework — Core: Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)
