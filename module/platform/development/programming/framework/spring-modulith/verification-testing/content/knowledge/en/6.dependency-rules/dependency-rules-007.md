# Dependencies via Resources or Bean Names

A Spring Modulith application can have dependencies between two modules that **cannot be seen merely by inspecting Java `import` statements**. For example, the `orders` module calls `applicationContext.getBean("inventoryStockLookup")` or reads the file `classpath:inventory/policies/stock-policy.properties`. Both can make `orders` depend on how `inventory` organizes its beans or resources, yet bean names and resource paths are just **strings**, which do not by themselves create a Java-type dependency edge to `inventory`.

This lesson belongs to the **Dependency rules** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The overall goal is verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing, and placing quality gates in CI to block invalid dependencies and regressions. In this lesson specifically, we distinguish **static dependencies analyzable via Java types** from **dynamic dependencies via resources or bean names**, and choose the right verification approach for each case.

## 1. Getting Three Easily Confused Concepts Right

In the Spring ecosystem, the word "resource" can appear in three different contexts:

| Concept | Example | Nature |
| --- | --- | --- |
| **Classpath / file resource** | `classpath:inventory/policies/stock-policy.properties` | An asset packaged or loaded from a location |
| **`@Resource` annotation** | `@Resource(name = "inventoryStockLookup")` | A Spring and Jakarta mechanism for injecting objects by name/rules |
| **Bean name** | `"inventoryStockLookup"` | Identifier of a bean in a Spring `ApplicationContext` |

A file resource **is not** a Java application module. The `@Resource` annotation **is not synonymous** with reading a file. A bean name **does not carry the target bean's Java type** just because a developer named it after a module.

To gauge the degree of coupling, always ask: **Who consumes this string?** Does it actually resolve to a bean or file owned by another module? Does the source code simultaneously reference a Java type belonging to another module?

## 2. Context: `orders` Uses Stock Information from `inventory`

Suppose the application has this structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderAvailabilityService.java
│   ├── OrderReorderAdvisor.java
│   ├── package-info.java
│   └── internal
│       └── OrderStockConfiguration.java
└── inventory
    ├── StockLookup.java
    ├── StockPolicy.java
    ├── StockPolicyReader.java
    └── internal
        ├── DefaultStockLookup.java
        └── ClasspathStockPolicyReader.java

src/main/resources
└── inventory
    └── policies
        └── stock-policy.properties
```

Under Spring Modulith's default detection, `orders` and `inventory` are two application modules; `inventory.internal` is an internal package of the `inventory` module. Types in the `inventory` root package form its default API when the module is a **closed module**. The `stock-policy.properties` file sits on the application's resource path; it does not become a *Java application module* merely because its folder is named `inventory`.

We will compare two ways `orders` uses stock lookup capability:

```mermaid
flowchart LR
    O["orders"]
    I["inventory"]
    O -->|"StockLookup (public Java type)"| I
    O -.->|"Bean name or resource path"| I
```

Solid line: Java type reference that can contribute to Spring Modulith's dependency graph. Dashed line: usage relationship by name or location, which may only be determined by reading configuration or running the application.

## 3. Dependencies via Bean Name `getBean(String)`

The `inventory` module can register a bean with an explicit name:

```java
// com/example/shop/inventory/StockLookup.java
package com.example.shop.inventory;

public interface StockLookup {
    boolean inStock(String sku);
}
```

```java
// com/example/shop/inventory/internal/DefaultStockLookup.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockLookup;
import org.springframework.stereotype.Service;

@Service("inventoryStockLookup")
class DefaultStockLookup implements StockLookup {
    @Override
    public boolean inStock(String sku) {
        return "SKU-001".equals(sku);
    }
}
```

If `orders` looks up the bean by name and only keeps the `Object` type:

```java
// com/example/shop/orders/internal/OrderStockConfiguration.java
package com.example.shop.orders.internal;

import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Component;

@Component
class OrderStockConfiguration {
    private final ApplicationContext context;

    OrderStockConfiguration(ApplicationContext context) {
        this.context = context;
    }

    String selectedBeanType() {
        Object bean = context.getBean("inventoryStockLookup");
        return bean.getClass().getName();
    }
}
```

`orders` **depends at runtime** on the Spring context containing a bean named `inventoryStockLookup`. Renaming the bean, changing profiles, conditional registration, the bootstrapped module scope, or removing the bean can cause `getBean(String)` to throw an exception. Yet from the line `getBean("inventoryStockLookup")`, a Java type analyzer cannot be certain which module owns the target bean's type: the bean name is resolved at runtime.

**Important:** this code is not automatically a type dependency edge `orders → inventory` detected by `ApplicationModules.verify()`; it is a **name-based runtime contract** that needs additional review. If a class in `orders` also declares the `inventory.StockLookup` type elsewhere, that type reference still creates a normal static edge.

Bean names belong to the **Spring `ApplicationContext`** namespace, not the application module API namespace. Spring Boot commonly rejects two beans with the same name in one context under typical settings, though overriding customizations, aliases, profiles, or multiple contexts can make resolution more complex. Do not treat bean names as a stable inter-module API without explicit contracts and tests.

## 4. `@Resource(name = ...)` and `@Qualifier(...)`: Look at Both Name and Type

### 4.1. `@Resource` with a Bean Name and `Object`-Typed Field

In a Spring Boot 3.x project with Jakarta annotations:

```java
// Illustrative code in the orders module
package com.example.shop.orders;

import jakarta.annotation.Resource;
import org.springframework.stereotype.Component;

@Component
class NamedStockConsumer {

    @Resource(name = "inventoryStockLookup")
    private Object bean;

    String implementationName() {
        return bean.getClass().getSimpleName();
    }
}
```

Declaring `@Resource(name = "inventoryStockLookup")` instructs Spring to resolve the bean by the specified name. **The `Object` field type does not reveal which module owns the bean**. Thus, the relationship where `orders` needs an `inventory` bean can exist at runtime without appearing as a direct static edge to `inventory` from this snippet alone.

The `jakarta.annotation.Resource` annotation is a library type; `@Resource` on a field **does not itself mean** `orders` imports a class from module B. Exact resolution also depends on the Spring context and injection conventions; this example specifies `name` explicitly to focus on name-based dependencies.

### 4.2. `@Qualifier` Paired with a Type from B

Compare that with constructor injection using a contract:

```java
// com/example/shop/orders/OrderAvailabilityService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockLookup;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderAvailabilityService {
    private final StockLookup stockLookup;

    public OrderAvailabilityService(
            @Qualifier("inventoryStockLookup") StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    public boolean canCreateOrder(String sku) {
        return stockLookup.inStock(sku);
    }
}
```

Here **two distinct relationships** exist:

1. `StockLookup`, owned by the `inventory` module, creates the **type dependency `orders → inventory`**.
2. `"inventoryStockLookup"` selects a bean candidate by qualifier at runtime. This string is not the primary cause of the type edge.

The snippet above is clearer because the business contract is expressed via an interface. If only one matching `StockLookup` bean exists, the project can drop `@Qualifier` to reduce coupling to bean names; if multiple implementations exist, qualifiers or a strategy-selection mechanism may be needed and should be tested.

### 4.3. `@DependsOn` and Bean Names Also Create Operational Constraints

```java
// Standalone example in the orders module
@org.springframework.context.annotation.DependsOn("inventoryCacheInitializer")
@org.springframework.stereotype.Component
class OrdersWarmup {}
```

`@DependsOn("inventoryCacheInitializer")` is a constraint on bean initialization/destruction order by name. It can affect `orders`'s startup when the target bean is absent, but **does not by itself prove a Java type reference** to the `inventory` module. Using `@DependsOn` to force ordering between two modules can hide coupling to initialization details and should be evaluated alongside business boundaries.

## 5. Dependencies via Files in `classpath:`

In Java, assets in `src/main/resources` are typically packaged onto the classpath. If the `inventory` module owns the stock policy:

```properties
# src/main/resources/inventory/policies/stock-policy.properties
minimum-stock=5
```

Code in `orders` might read it directly:

```java
// com/example/shop/orders/internal/OrderPolicyFileReader.java
package com.example.shop.orders.internal;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.springframework.core.io.ClassPathResource;

class OrderPolicyFileReader {

    int minimumStock() throws IOException {
        var resource = new ClassPathResource(
                "inventory/policies/stock-policy.properties");

        var properties = new Properties();
        try (InputStream input = resource.getInputStream()) {
            properties.load(input);
        }
        return Integer.parseInt(properties.getProperty("minimum-stock"));
    }
}
```

`ClassPathResource` is a Spring Framework type and `Properties` belongs to standard Java; the word `inventory` only appears in **the path string**. Even though `orders` reads data owned by `inventory`, the snippet above never names a Java type belonging to `inventory`. Therefore, **a dependency on a data resource** can exist without Java-type boundary verification confirming it.

Risk arises when `inventory` renames the path, changes the `minimum-stock` key, changes the file format, or moves storage elsewhere. `orders` can fail at runtime without changing a single Java import.

Several characteristics of classpath resources:

- `ClassPathResource` reads assets through a classloader. In JAR-packaged applications, the asset may live inside a JAR; do not assume you can convert it to a `java.io.File` on the filesystem.
- `Resource#getInputStream()` can work with resources inside a JAR, but will fail if the resource is missing or unreadable.
- The same resource path can be packaged by multiple dependencies. Avoid overly generic names and establish clear namespace conventions.
- A path like `inventory/policies/...` communicates ownership intent; **it is not a Java-type boundary automatically enforced by Spring Modulith**.

This is a kind of coupling that must be managed as a **resource/data contract**.

## 6. Resources Selected from Configuration and Profiles

A resource can be selected via `application.yml`:

```yaml
orders:
  stock-policy-location: classpath:inventory/policies/stock-policy.properties
```

And injected via Spring:

```java
// Standalone example in the orders module
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.Resource;
import org.springframework.stereotype.Component;

@Component
class ConfiguredPolicySource {

    private final Resource resource;

    ConfiguredPolicySource(
            @Value("${orders.stock-policy-location}") Resource resource) {
        this.resource = resource;
    }

    Resource selectedResource() {
        return resource;
    }
}
```

Here `Resource` is **the `org.springframework.core.io.Resource` interface**, not the `jakarta.annotation.Resource` annotation from the earlier section. Spring can convert the `classpath:...` location into a `Resource` object via property/bean conversion mechanisms.

What needs testing is **the actual configuration value**. The `test` profile may use a mock asset, while the `prod` profile uses a different location or an unpackaged file. Passing `@ApplicationModuleTest` with test configuration is not enough to guarantee production paths are right.

Resource-based dependencies can be more complex than a static file: `ResourceLoader.getResource(location)` supports protocol-based locations, while `classpath*:` and `ResourcePatternResolver` can match multiple resources. In these cases, search order, result counts, and resource sources should be verified with integration tests.

## 7. Why Might `ApplicationModules.verify()` Miss These?

A typical structural verification test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Calling `verify()` checks applicable architectural constraints, including **dependency cycles between application modules**, **accessing another module's internals**, and **adhering to `allowedDependencies` when declared**. These rules are built from the module model and structural relationships recognized by Spring Modulith/ArchUnit.

Therefore:

| Occurrence in `orders` | Confirmable from type dependencies? | Complementary checks |
| --- | --- | --- |
| Field `inventory.StockLookup lookup` | Has a type reference to `inventory` | `verify()`, module tests for wiring |
| `context.getBean("inventoryStockLookup")` | Bean name does not directly indicate module B's type | Spring context test confirming bean/qualifier |
| `@Resource(name = "inventoryStockLookup") Object bean` | Bean name and `Object` do not directly point to B | Injection test with the real bean |
| `new ClassPathResource("inventory/policies/stock-policy.properties")` | Path is not a Java type reference to B | Tests for resource existence, format, and ownership |
| `@Value("${orders.stock-policy-location}") Resource r` | Location comes from runtime configuration | Profile and packaged-location tests |

**Passing `verify()` does not prove every string-based interaction is valid.** Conversely, if the same class also uses `inventory.StockLookup` in a field, parameter, return type, or direct Java call, that static dependency can still be detected. Both kinds of relationships can easily coexist.

Do not conclude that every use of `@Resource` or a resource file is a Spring Modulith violation. The real question is **whether it crosses a contract agreed upon by the modules**, and whether there is a check covering that risk.

## 8. Do `allowedDependencies` and Named Interfaces Help?

The `orders` module can explicitly state which application modules it is allowed to reference:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

The declaration above constrains **application dependencies according to the rules Spring Modulith verifies**. It does not create an `orders → inventory` edge when there is no actual Java reference yet. Nor does it cause the tool to automatically infer that `"inventoryStockLookup"` or `"inventory/policies/stock-policy.properties"` belongs to the `inventory` module.

If you only want to allow a specific group of interfaces in a dedicated package of B, you can expose a **named interface**:

```java
// com/example/shop/inventory/api/package-info.java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.inventory.api;
```

And restrict it:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.example.shop.orders;
```

Then the required types must be placed in the exposed `inventory.api` package. Named interfaces are a mechanism for exposing **Java-type APIs**. They **do not turn a resource directory into an API**, nor do they ensure bean names are governed under the same namespace. Bean names and resources need their own contract conventions when sharing is genuinely required.

## 9. Improvement: Let Module B Own Both the Resource and Its Reader

If `inventory` owns `stock-policy.properties`, a design with clear boundaries lets **`inventory` read the file and expose a typed API**, rather than letting `orders` read `inventory`'s internal path.

### 9.1. Public API Defined by `inventory`

```java
// com/example/shop/inventory/StockPolicy.java
package com.example.shop.inventory;

public record StockPolicy(int minimumStock) {}
```

```java
// com/example/shop/inventory/StockPolicyReader.java
package com.example.shop.inventory;

public interface StockPolicyReader {
    StockPolicy currentPolicy();
}
```

### 9.2. `inventory.internal` Reads and Parses the Resource

```java
// com/example/shop/inventory/internal/ClasspathStockPolicyReader.java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockPolicy;
import com.example.shop.inventory.StockPolicyReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

@Component
class ClasspathStockPolicyReader implements StockPolicyReader {

    @Override
    public StockPolicy currentPolicy() {
        var resource = new ClassPathResource(
                "inventory/policies/stock-policy.properties");
        var values = new Properties();

        try (InputStream input = resource.getInputStream()) {
            values.load(input);
        } catch (IOException error) {
            throw new UncheckedIOException("Failed to read stock policy", error);
        }

        String raw = values.getProperty("minimum-stock");
        if (raw == null) {
            throw new IllegalStateException("Missing minimum-stock key");
        }
        return new StockPolicy(Integer.parseInt(raw));
    }
}
```

### 9.3. `orders` Only Receives the Typed Contract

```java
// com/example/shop/orders/OrderReorderAdvisor.java
package com.example.shop.orders;

import com.example.shop.inventory.StockPolicyReader;
import org.springframework.stereotype.Service;

@Service
public class OrderReorderAdvisor {
    private final StockPolicyReader policyReader;

    public OrderReorderAdvisor(StockPolicyReader policyReader) {
        this.policyReader = policyReader;
    }

    public boolean shouldReviewStock(int remainingStock) {
        return remainingStock < policyReader.currentPolicy().minimumStock();
    }
}
```

Now `orders` has an explicit **`orders → inventory`** edge via `StockPolicyReader`, which can be checked against `allowedDependencies` and B's API. The `orders` module no longer knows the implementation bean name or resource path. The `inventory` module can switch from reading the classpath to a database or remote config without breaking `orders`'s API as long as the contract holds.

This design does not eliminate the dependency between the two modules; it **turns an implicit dependency on implementation details into an explicit dependency on a published contract**. That explicitness makes reviews, testing, and refactoring safer.

## 10. Testing Resources and Beans at the Right Level

### 10.1. Unit Test for the Policy File

A test that reads the actual resource helps catch missing files or renamed keys:

```java
package com.example.shop.inventory;

import static org.junit.jupiter.api.Assertions.assertEquals;
import java.io.InputStream;
import java.util.Properties;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;

class StockPolicyResourceTests {

    @Test
    void stockPolicyResourceContainsMinimumStock() throws Exception {
        var resource = new ClassPathResource(
                "inventory/policies/stock-policy.properties");
        var values = new Properties();
        try (InputStream input = resource.getInputStream()) {
            values.load(input);
        }
        assertEquals("5", values.getProperty("minimum-stock"));
    }
}
```

This test confirms **the specific asset contents** on the test classpath. It does not confirm every deployment profile, every runtime-varying path, or that `orders` is architecturally allowed to use that resource.

### 10.2. `@ApplicationModuleTest` for Wiring and Behavior

Testing the `orders` module with its direct dependencies:

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {

    @Autowired
    OrderReorderAdvisor advisor;

    @Test
    void usesThePublishedInventoryPolicy() {
        assertTrue(advisor.shouldReviewStock(4));
        assertFalse(advisor.shouldReviewStock(5));
    }
}
```

With `minimum-stock=5` in the example, this test verifies that `orders`'s bean can use `inventory`'s contract and produce expected outcomes. `DIRECT_DEPENDENCIES` bootstraps modules that `orders` directly depends on **according to the recognized model**.

If `orders` **only** uses `getBean(String)` without a type edge, the dependency model may omit `inventory` from the direct dependency set. The test could then fail due to a missing bean even though the full application runs. That is a signal to investigate the implicit contract, not a reason to blindly switch every test to `ALL_DEPENDENCIES`.

**Limitation:** Spring context bootstrap scoping does not necessarily strip other modules' classes/resources from the JVM classpath. A resource may still be readable in a module-scoped test. Therefore, tests need business assertions and resource-ownership rules; merely verifying that the context boots is insufficient to prove boundaries are sound.

## 11. CI Quality Gates to Prevent Name-Based Dependencies from Breaking

`ApplicationModules.verify()` is one part of a quality gate, but when resources and bean names are involved, add contract-specific tests:

| Quality gate | Target failure mode |
| --- | --- |
| `ApplicationModules.verify()` | Forbidden Java edges, internal access, cycles under active rules |
| Test confirming resource exists and parses | Renamed path/format/key, unpackaged resource |
| `@ApplicationModuleTest` with business assertions | Bean wiring, qualifier/name, and behavior during module bootstrap |
| Configuration/profile integration tests | Resource locations and bean registrations varying by environment |
| Database/event tests if policies flow through repositories or messages | Schema contracts, transactions, and events not inferable from names alone |

An illustrative verification flow:

```text
Pull request / merge request
    ↓
Compile Java + test classes
    ↓
JUnit ModularityTests       → verify() architecture
    ↓
Unit test resource          → resource exists and has valid format
    ↓
@ApplicationModuleTest      → right bean, right contract
    ↓
Integration tests needed    → profile, database, events, real resources
    ↓
Merge when required quality gates PASS
```

In CI, ensure jobs actually **run the tests**, rather than skipping them via `skipTests` or misconfigured filters, and that the test environment has the corresponding resources and profiles. Running only `verify()` allows bean-name, resource-name, or file-content changes to cause runtime failures without breaking the Java type graph.

When stricter rules are needed, a project can write custom tests/ArchUnit rules to restrict `ApplicationContext.getBean(String)` outside infrastructure layers, or check `classpath:inventory/...` strings in `orders` code according to resource-ownership conventions. These are **additional project-defined policies**, not default rules automatically enforced by `ApplicationModules.verify()`. Allow intentional exceptions and inspect dynamically configured names as well.

## 12. How to Review a Change Containing Bean Names or Resources

A practical workflow:

1. **Locate where names appear**: `getBean("...")`, `@Resource(name = "...")`, `@Qualifier`, `@DependsOn`, `@Value`, `ClassPathResource`, `ResourceLoader`, or configuration files.
2. **Find the owner**: which module registers the bean, which module manages the file, and who is authorized to change names or structure?
3. **Check parallel type references**: are there any fields, parameters, return types, or direct Java calls to module B? If so, `verify()` still applies to that edge.
4. **Determine whether this is a public contract or an internal detail**: should module A know an implementation bean name or internal file path inside B?
5. **Assess impact of renames/profile changes**: are there resource unit tests, context tests, integration tests, and clear error diagnostics?
6. **Consider replacing with a typed API**: let B manage the resource/bean and expose an interface or DTO in its public package; keep name-based coupling only when genuinely required by architecture.
7. **Run `verify()` and complementary tests**, and check CI results before merging.

In multi-module applications, namespacing resources under `inventory/...` helps humans stay organized, but does not replace API exposure mechanisms. Similarly, using `@Service("inventoryStockLookup")` can aid bean selection, yet does not guarantee other modules are permitted to depend on that bean.

## 13. Exercise: Distinguishing Dependency Types

Suppose `orders` is only permitted to use `inventory`'s public API. Bean `inventoryStockLookup` is provided by a class in `inventory.internal`. The file `inventory/policies/stock-policy.properties` also falls under `inventory`'s business ownership.

| Code snippet in `orders` | Conclusion |
| --- | --- |
| `context.getBean("inventoryStockLookup")` | Possible runtime coupling by name; target type/module cannot be inferred from the string alone |
| `@Resource(name = "inventoryStockLookup") Object bean` | Injection by name, can obscure the module owning the bean |
| `@Qualifier("inventoryStockLookup") StockLookup lookup` | Has static edge `orders → inventory` due to **the `StockLookup` type**, plus a name constraint |
| `new ClassPathResource("inventory/policies/stock-policy.properties")` | Resource dependency by location/format; does not by itself create a type edge to `inventory` |
| `Resource r` from `@Value("${orders.stock-policy-location}")` | Location in runtime configuration; requires profile tests |
| `private StockPolicyReader policyReader;` if `StockPolicyReader` is an interface in `inventory`'s API | Has Java type reference `orders → inventory` via field type |
| `@ApplicationModule(allowedDependencies = "inventory")` | Policy declaration; this string alone does not create an actual dependency edge |

**Question 1.** Why does switching from `getBean("inventoryStockLookup")` to injecting `StockLookup` aid architectural verification?

**Answer:** `orders` begins referencing the `StockLookup` type in `inventory`'s API directly. The verifier can check dependency direction and `allowedDependencies`/API constraints rather than trying to infer from a bean name string.

**Question 2.** Does `ApplicationModules.verify()` passing prove that `stock-policy.properties` exists and contains the right `minimum-stock` key?

**Answer:** No. Module structural verification is not a resource content check. You need unit tests that read/parse the resource and integration tests if the location depends on runtime configuration.

**Question 3.** If `@ApplicationModuleTest(STANDALONE)` can still read `classpath:inventory/policies/stock-policy.properties`, does that mean `orders` is permitted to access `inventory`'s internal resources?

**Answer:** No. The test context restricts bootstrapped beans/modules, while resources may still sit on the classpath. Being able to read a resource proves accessibility in the test environment, not the soundness of the architectural contract.

**Question 4.** If only the bean name `inventoryStockLookup` is changed, which part of CI is likely to catch the break?

**Answer:** Spring context tests that exercise name-based injection or lookup; `verify()` may still pass because Java types did not change. Keep assertions on wiring and behavior, especially across critical profiles.

Key point to remember: **bean names and resource paths are runtime contracts** that can create cross-module coupling without necessarily appearing as Java type edges. **`ApplicationModules.verify()` protects the boundaries of recognized structural relationships**, while `@ApplicationModuleTest`, resource unit tests, integration tests, and CI quality gates test name/location risks. Sustainable designs typically let the module owning the bean and resource expose a **typed, stable API**, and have other modules consume that contract.

## References

- [Spring Modulith — Fundamentals: Application Modules, APIs and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Framework — Using `@Resource`](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/resource.html)
- [Spring Framework — Resources](https://docs.spring.io/spring-framework/reference/core/resources.html)
- [Spring Framework — Fine-tuning Annotation-based Autowiring with Qualifiers](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-qualifiers.html)
