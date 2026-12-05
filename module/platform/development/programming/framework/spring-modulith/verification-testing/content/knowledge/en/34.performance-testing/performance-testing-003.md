# Reducing Out-of-Module-Scope Beans

## Learning Objectives

After this lesson, you will be able to:

1. Identify **application beans outside the target module** and distinguish them from Spring infrastructure beans, API-boundary mocks, and beans genuinely required for the test.
2. Explain why `@ApplicationModuleTest(mode = STANDALONE)` generally starts up leaner than `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES`, yet **does not guarantee that bean count equals class count inside the module**.
3. Write a JUnit test running the **real service inside the `orders` module**, using `@MockitoBean` only for `catalog`'s public API outside the module.
4. Use `ApplicationContext.containsBean(...)`, `getBeanNamesForType(...)`, and `getBeanDefinitionCount()` to collect concrete evidence of bootstrap scope.
5. Compare **the same use case** running in `STANDALONE` and `DIRECT_DEPENDENCIES` without accidentally mocking the implementation under test.
6. Recognize how out-of-module beans slip into a context: `@Import`, test configurations using an overly broad `@ComponentScan`, `@Bean` definitions in root configurations, or expanded bootstrap scopes.
7. Distinguish **eliminating out-of-scope beans** from **disabling auto-configuration**, **increasing cache hits**, and **reducing the cost of an intra-module bean** — three separate problems.
8. Build regression checks and CI quality gates that keep contexts lean without dropping `ApplicationModules.verify()`, transactions, events, or necessary integration tests.

This lesson belongs to the **Performance tests** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** track: building skills to verify architectural boundaries with `ApplicationModules`, dependency rules, `@ApplicationModuleTest`, event/database/integration testing, and CI quality gates. The focus here is **reducing application beans outside the test scope**, rather than repeating the introduction to Spring TestContext caching or making every test start fast by mocking away logic.

> **Illustrative code:** Java 17+, Spring Boot 3.4–3.5, Spring Framework 6.2, Spring Modulith 1.3–1.4, JUnit Jupiter, AssertJ, and Mockito. Examples use `@MockitoBean` from Spring Framework 6.2; with Spring Boot 4/Modulith 2.x, update starters and imports to match your actual BOM.

## 1. Define “Out-of-Scope Beans” Properly Before Optimizing

Suppose an application has three application modules:

- `orders`: receives order placement requests and orchestrates the use case.
- `catalog`: checks book availability, with an adapter to stock data.
- `notifications`: sends notifications, potentially with an email client or message broker.

To test `orders`'s business logic in isolation, we **do not need** to instantiate `catalog`'s real adapter or `notifications`'s sender client. However, `orders` still needs an object fulfilling **the `StockCatalog` contract**. The appropriate solution is typically:

```mermaid
flowchart LR
    T["OrdersStandaloneScopeTests"] --> O["orders.OrderApplication<br/>real service"]
    O --> P["catalog.StockCatalog<br/>MockitoBean"]
    C["catalog.internal.CatalogStockAdapter"] -.->|"not bootstrapped"| O
    N["notifications.NotificationSender"] -.->|"not bootstrapped"| O
```

**Classify before removing:**

| Component | Example | Should it be in `orders STANDALONE` tests? |
| --- | --- | --- |
| Business bean belonging to `orders` | `DefaultOrderApplication` | **Yes**, to verify real logic |
| Public API of an external module, mocked | `StockCatalog` | **Yes**, when the use case needs that port |
| Internal implementation of an external module | `CatalogStockAdapter` | **No**, when the goal is isolating `orders` |
| External application bean with no direct dependency | `NotificationSender` | **No** |
| Spring Boot/Framework infrastructure | Environment, configuration processor, transaction/security infrastructure when needed | **Depends on functionality**, not banned by package name |
| Intentionally imported configuration | Test fixtures, converters, real security config | Inspect specific rationale and scope |

**Never establish a rule that “the context may only contain beans in the `orders` package.”** A valid module test can still contain beans supplied by Spring Boot auto-configuration, Mockito bean overrides, and appropriate shared/test infrastructure. What should be eliminated are **out-of-scope application implementations that do not serve the contract under test**.

### Two Different Kinds of Cost

A bean can add:

1. **Startup cost:** scanning, bean definition registration, auto-configuration processing, singleton creation, proxy creation, opening connections, and loading metadata.
2. **Test runtime cost:** DB/broker queries, schedulers, event listeners, or background tasks affecting tests even if the bean itself instantiates quickly.

Removing an unneeded bean can help both, but **fewer beans does not always mean lower total runtime**. Final conclusions must be measured under identical conditions while preserving required test coverage.

## 2. A Self-Contained Example: `orders`, `catalog`, and `notifications`

Design a small demo containing **real in-module beans**, **named out-of-scope beans**, and a **public API used for mocking**:

```text
src/main/java/com/acme/store/
├── StoreApplication.java
├── orders/
│   ├── OrderApplication.java
│   ├── OrderReceipt.java
│   ├── StockRejectedException.java
│   └── internal/
│       └── DefaultOrderApplication.java
├── catalog/
│   ├── StockCatalog.java
│   └── internal/
│       └── CatalogStockAdapter.java      <- bean named catalogStockAdapter
└── notifications/
    └── NotificationSender.java           <- bean named notificationSender

src/test/java/com/acme/store/
├── ModuleArchitectureTests.java
└── orders/
    ├── OrdersStandaloneScopeTests.java
    └── OrdersWithCatalogScopeTests.java
```

### Spring Boot Application

```java
// src/main/java/com/acme/store/StoreApplication.java
package com.acme.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

### `catalog` Exposes a Port Instead of Its Implementation

```java
// src/main/java/com/acme/store/catalog/StockCatalog.java
package com.acme.store.catalog;

public interface StockCatalog {
    boolean hasStock(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/store/catalog/internal/CatalogStockAdapter.java
package com.acme.store.catalog.internal;

import com.acme.store.catalog.StockCatalog;
import org.springframework.stereotype.Service;

@Service("catalogStockAdapter")
public class CatalogStockAdapter implements StockCatalog {

    @Override
    public boolean hasStock(String sku, int quantity) {
        return "BK-42".equals(sku) && quantity <= 5;
    }
}
```

The bean name `catalogStockAdapter` is declared **explicitly** so tests can query the context to see whether this implementation was bootstrapped. The class is `public` for demonstration purposes; that **does not make it part of the application module's public API**: it still resides inside `catalog.internal`.

### `notifications` Does Not Participate in the Order Placement Use Case

```java
// src/main/java/com/acme/store/notifications/NotificationSender.java
package com.acme.store.notifications;

import org.springframework.stereotype.Component;

@Component("notificationSender")
public class NotificationSender {

    public String channel() {
        return "email";
    }
}
```

In the demo, `orders` **neither imports, injects, nor calls** `NotificationSender`. This bean exists to prove that `STANDALONE` excludes unrelated application components, rather than only verifying catalog mocking.

In production, this sender might depend on an SMTP/Kafka client, scheduler, or connection pool. Do not add heavy dependencies like those into the demo solely to create artificial wait time.

### API and Real Service in `orders`

```java
// src/main/java/com/acme/store/orders/OrderReceipt.java
package com.acme.store.orders;

public record OrderReceipt(
        String orderId, String sku, int quantity) {
}
```

```java
// src/main/java/com/acme/store/orders/OrderApplication.java
package com.acme.store.orders;

public interface OrderApplication {
    OrderReceipt place(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/store/orders/StockRejectedException.java
package com.acme.store.orders;

public class StockRejectedException extends RuntimeException {

    public StockRejectedException() {
        super("Insufficient stock");
    }
}
```

```java
// src/main/java/com/acme/store/orders/internal/DefaultOrderApplication.java
package com.acme.store.orders.internal;

import com.acme.store.catalog.StockCatalog;
import com.acme.store.orders.OrderApplication;
import com.acme.store.orders.OrderReceipt;
import com.acme.store.orders.StockRejectedException;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderApplication implements OrderApplication {

    private final StockCatalog stockCatalog;

    DefaultOrderApplication(StockCatalog stockCatalog) {
        this.stockCatalog = stockCatalog;
    }

    @Override
    public OrderReceipt place(String sku, int quantity) {
        if (!stockCatalog.hasStock(sku, quantity)) {
            throw new StockRejectedException();
        }

        return new OrderReceipt(
                "order-" + sku + "-" + quantity,
                sku,
                quantity);
    }
}
```

The service in `orders.internal` runs for real. The **only cross-module dependency** is `StockCatalog`, published at the `catalog` base package, which avoids exposing `catalog.internal.CatalogStockAdapter`.

### Sample Project Dependencies

Gradle Groovy DSL, assuming Spring Boot and Spring Modulith BOMs manage compatible versions:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

The example **does not need** web, JPA, RabbitMQ, or Kafka starters. When real tests must cover HTTP, transactions, events, or databases, include the starters required for those capabilities; **never strip out genuinely needed infrastructure just to shrink the context**.

## 3. `STANDALONE`: Keep the Real `orders` Service, Exclude Out-of-Module Implementations

This is the core JUnit test. Place it in **the base package of the `orders` module**:

```java
// src/test/java/com/acme/store/orders/OrdersStandaloneScopeTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import com.acme.store.catalog.StockCatalog;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.STANDALONE,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersStandaloneScopeTests {

    @Autowired
    ConfigurableApplicationContext context;

    @Autowired
    OrderApplication orders;

    @MockitoBean
    StockCatalog stockCatalog;

    @Test
    void loadsOnlyRequiredApplicationCollaborators() {
        // The orders service is present as a real bean.
        assertThat(context.getBeanNamesForType(
                OrderApplication.class)).hasSize(1);
        assertThat(Mockito.mockingDetails(orders).isMock())
                .isFalse();

        // The catalog port has a single mock satisfying the dependency.
        assertThat(context.getBeanNamesForType(
                StockCatalog.class)).hasSize(1);
        assertThat(Mockito.mockingDetails(stockCatalog).isMock())
                .isTrue();

        // Both out-of-scope application implementations are not loaded.
        assertThat(context.containsBean("catalogStockAdapter"))
                .isFalse();
        assertThat(context.containsBean("notificationSender"))
                .isFalse();
    }

    @Test
    void executesOrdersBusinessLogicNotJustMockResponse() {
        given(stockCatalog.hasStock("BK-42", 2))
                .willReturn(true);

        OrderReceipt receipt = orders.place("BK-42", 2);

        assertThat(receipt.orderId())
                .isEqualTo("order-BK-42-2");
        assertThat(receipt.quantity()).isEqualTo(2);
        then(stockCatalog).should().hasStock("BK-42", 2);
    }

    @Test
    void rejectsWhenExternalPortSaysNoStock() {
        given(stockCatalog.hasStock("BK-42", 8))
                .willReturn(false);

        assertThatThrownBy(() ->
                orders.place("BK-42", 8))
                .isInstanceOf(StockRejectedException.class);
        then(stockCatalog).should().hasStock("BK-42", 8);
    }
}
```

**What this test proves:**

1. Spring creates `OrderApplication` from the **real `DefaultOrderApplication`** in `orders`, not a mock of the service.
2. `StockCatalog` has a mock bean provided by `@MockitoBean`; the real `catalogStockAdapter` **is absent**.
3. `notificationSender`, which is not needed for this use case, **is also absent**.
4. Both the accepted and rejected branches execute **`orders` business logic** and invoke the `StockCatalog` port with the expected arguments.

In this lesson, `Mockito.mockingDetails(orders).isMock()` helps catch a common test regression: someone accidentally replaces the real `OrderApplication` with a mock so the test only checks stubbing. Confirming “not a Mockito mock” **does not prove full behavioral correctness on its own**; that is why the two business assertions remain essential.

### `@MockitoBean` Does Not Mean “All Catalog Beans Are Loaded”

In Spring Framework 6.2, `@MockitoBean` defaults to **REPLACE_OR_CREATE**: if no matching bean exists in the context, the framework creates a new mock. Under `STANDALONE`, the catalog implementation is intentionally not scanned, so the mock supplies the bean injected into the service.

Do not use:

```java
// CONFIGURATION UNSUITABLE FOR THE DEMO'S STANDALONE MODE:
@MockitoBean(enforceOverride = true)
StockCatalog stockCatalog;
```

`enforceOverride = true` requires an **existing target bean to replace**; in this test we need to **create a mock because the external-module bean is not bootstrapped**.

### Do Not Misinterpret the Scope Assertion

`context.containsBean("catalogStockAdapter") == false` confirms that the **named application bean** is not registered in the context. It does not claim that all of `com.acme.store.catalog` vanished from the **classpath**: `StockCatalog.class` and the adapter bytecode are still present during compilation.

Spring Modulith limits **which components are bootstrapped**, rather than isolating each module in a separate Java process or classloader.

## 4. Comparing `DIRECT_DEPENDENCIES`: Out-of-Module Beans Can Be Intentional

If the goal shifts to “verify that `orders` collaborates with the **real `catalog` implementation**,” widen the scope intentionally and **remove the mock**:

```java
// src/test/java/com/acme/store/orders/OrdersWithCatalogScopeTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class OrdersWithCatalogScopeTests {

    @Autowired
    ApplicationContext context;

    @Autowired
    OrderApplication orders;

    @Test
    void includesRealCatalogButStillExcludesNotifications() {
        assertThat(context.containsBean("catalogStockAdapter"))
                .isTrue();
        assertThat(context.containsBean("notificationSender"))
                .isFalse();

        assertThat(orders.place("BK-42", 2).orderId())
                .isEqualTo("order-BK-42-2");
    }

    @Test
    void catalogRejectsUnavailableQuantityForReal() {
        org.assertj.core.api.Assertions.assertThatThrownBy(
                () -> orders.place("BK-42", 9))
                .isInstanceOf(StockRejectedException.class);
    }
}
```

With the graph `orders → catalog`, `DIRECT_DEPENDENCIES` bootstraps **orders + catalog**. The `CatalogStockAdapter` implementation now becomes an **intentionally in-scope bean**. `notifications` is still outside `orders`'s dependency tree and does not need to start.

| Test | Business modules bootstrapped | `catalogStockAdapter` | `notificationSender` |
| --- | --- | --- | --- |
| `STANDALONE` + mocked public `StockCatalog` | `orders` | **No** | **No** |
| `DIRECT_DEPENDENCIES`, no `StockCatalog` mock | `orders` + `catalog` | **Yes** | **No** |
| `ALL_DEPENDENCIES`, with current demo graph | `orders` + `catalog` | **Yes** | **No** |
| Full application context | Depends on full app configuration | Usually yes | Usually yes |

In the current demo, `ALL_DEPENDENCIES` **adds no modules** beyond `DIRECT_DEPENDENCIES` because `catalog` depends on no third module. A project with a transitive dependency such as `orders → catalog → pricing` behaves differently: `ALL_DEPENDENCIES` can additionally bootstrap `pricing` along with its infrastructure.

### An Anti-Pattern: Widening Scope While Still Mocking the Implementation Under Test

```java
@ApplicationModuleTest(
        mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES)
class MisleadingCrossModuleTests {

    @MockitoBean
    StockCatalog stockCatalog;
}
```

This snippet is an **illustrative skeleton**, lacking test methods and full imports. Widening the scope to run the real `catalog` module while keeping `@MockitoBean StockCatalog` can **replace the real implementation bean with a mock**. The test then **no longer verifies** `catalog`'s real processing, even though `DIRECT_DEPENDENCIES` was selected.

**Decide before editing annotations:** “Am I verifying `orders`'s contract with `catalog` through a mock,” or “am I verifying the real `catalog` implementation?” Each goal requires its own test.

## 5. Exclude Out-of-Module Beans at the Right API Boundary, Without Mocking Whole Modules

If `orders` depends on `catalog.StockCatalog`, the standard `STANDALONE` approach is **mocking one small port**, not mocking a dozen concrete services or replacing the `orders` service itself.

```text
Do:
orders.internal.DefaultOrderApplication
  -> catalog.StockCatalog           [public API; MockitoBean in test]

Do not:
orders.internal.DefaultOrderApplication
  -> catalog.internal.CatalogStockAdapter [internal implementation]

Does not prove real service:
OrderApplication                      [MockitoBean inside orders itself]
```

### A Proper Mock Satisfies Three Criteria

| Criterion | Check |
| --- | --- |
| Right **owner** | Interface belongs to another module's public API, not the service under test |
| Right **contract** | Mock returns needed scenarios; test still exercises branches of the real service |
| Right **scope** | Replaces only external-module collaborators; avoids pulling in another module's implementations |

When `@MockitoBean` names or sets vary across test classes, Spring TestContext **can generate distinct cache keys**. Within the same `STANDALONE` group, standardize mock sets and qualifiers if they are genuinely equivalent. However, **cache reuse is a separate concern** from deciding which beans belong in the context: a lean context fragmented across dozens of unique mock configurations can still slow down the test suite.

### When Should You Refactor Instead of Mocking?

If `orders` makes many deep calls into `catalog`, or a test must declare a long list of mocks across multiple modules:

1. Inspect static dependencies with `ApplicationModules.verify()`.
2. Check for public API or `allowedDependencies` violations.
3. Consider consolidating interactions into **one cohesive public facade/port**.
4. If the goal is simply notifying another module of an outcome, consider a **domain event** to reduce direct coupling.
5. If multiple modules truly must collaborate to verify a workflow, write an **intentional integration test** instead of pretending `STANDALONE` isolation fits every scenario.

A large number of external mocks is a **coupling signal worth reviewing**, not a reason to automatically build a test super-context or hide architectural violations.

## 6. Why Do Out-of-Scope Beans Still Slip Into the Context?

`@ApplicationModuleTest` in Spring Modulith 1.4 restricts **component scanning** and adjusts **auto-configuration/entity scan packages** according to the bootstrapped modules. However, component-scan filtering **is not** a sandbox capable of blocking bean definitions registered through other mechanisms.

### 6.1. `@Import` Can Register Beans Outside Scope

A test explicitly imports the `NotificationSender` component:

```java
// USE ONLY AS A DIAGNOSTIC EXPERIMENT FOR SCOPE LEAKS.
// src/test/java/com/acme/store/orders/OrdersLeakyImportTests.java
package com.acme.store.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.store.catalog.StockCatalog;
import com.acme.store.notifications.NotificationSender;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(NotificationSender.class)
class OrdersLeakyImportTests {

    @Autowired
    ApplicationContext context;

    @MockitoBean
    StockCatalog stockCatalog;

    @Test
    void explicitImportAddsUnrelatedComponent() {
        assertThat(context.containsBean("notificationSender"))
                .isTrue();
    }
}
```

This test demonstrates that an **explicit import** can bring a component from another module into the context, even when `STANDALONE` narrows default scanning. It is a **diagnostic experiment**, not a test to keep in a lean quality gate. Once observed, remove `@Import` (or delete the experimental class) and confirm `notificationSender` is absent again.

In real applications, `@Import` can sometimes be **legitimate**: for example, importing a test-specific configuration outside production modules or a real security policy needed by the use case. The question to ask is **why that bean needs to be registered**, rather than banning `@Import` outright.

### 6.2. Overly Broad `@ComponentScan` and Root Configurations

Examples of changes that need review:

```java
// ANTI-PATTERN WHEN YOU ONLY WANT TO RUN ORDERS ALONE:
@org.springframework.context.annotation.ComponentScan(
        basePackages = "com.acme.store")
class OverlyBroadTestConfiguration {
}
```

A custom `@ComponentScan` may **fail to preserve all exclude filters that Boot/Modulith applies during standard scanning**, depending on how it is wired into the context; as a result, out-of-module beans get pulled in. Never add an application-wide scanner just to fix a `NoSuchBeanDefinitionException` in `STANDALONE`.

Also inspect:

- `@Bean` methods placed directly in `StoreApplication` or a root configuration, which are processed as **explicit configuration**, unlike an `@Service` picked up via component scanning.
- `@ImportAutoConfiguration`, third-party auto-configurations, and shared infrastructure that may instantiate beans outside the target application package.
- Test configurations importing sets of integration adapters or a custom `@SpringBootTest(classes = ...)` that widens the bootstrap unexpectedly.

**Do not edit production `@SpringBootApplication(scanBasePackages=...)` just to speed up a test.** If the issue is confined to tests, check `@ApplicationModuleTest` scope and test-imported configurations first.

### 6.3. Why Not Assert That Every Bean's Package Starts with `orders`?

```java
// THIS IS THE WRONG IDEA — do not use as an architecture assertion:
// assertThat(context.getBeanDefinitionNames())
//     .allMatch(name -> beanType(name).getPackageName()
//         .startsWith("com.acme.store.orders"));
```

The snippet above does not compile standalone; its purpose is to illustrate an **anti-pattern**. A valid context legitimately contains:

- Framework beans from `org.springframework.*`.
- Proxy/AOP classes whose runtime type does not live in the service's package.
- The `StockCatalog` mock, whose **declared type belongs to `catalog`**, without bootstrapping the real `CatalogStockAdapter`.
- `@Bean` definitions whose implementation types come from libraries or shared infrastructure modules.

Therefore, a better assertion is a **narrow list of application components that must be absent** paired with the real beans **that must be present**.

## 7. Inspecting and Diagnosing Out-of-Scope Beans in Java/JUnit

### 7.1. Pinning Down Application Beans That Must Be Absent

The test in section 3 used two intentional markers:

```java
assertThat(context.containsBean("catalogStockAdapter"))
        .isFalse();
assertThat(context.containsBean("notificationSender"))
        .isFalse();
```

This approach has the advantage of **not instantiating beans just to count or inspect scope**: `containsBean` queries bean registration. If the project renames a bean, update these assertions or switch to **stable type-based checks**; avoid turning scope tests into a hardcoded list of every component.

If beans do not have explicit names, query by type:

```java
// Illustrative snippet placed inside a test with an injected ApplicationContext.
String[] orderBeans =
        context.getBeanNamesForType(OrderApplication.class);
assertThat(orderBeans).hasSize(1);
```

That check alone does not prove the service is **non-mock**; pair it with:

```java
assertThat(org.mockito.Mockito.mockingDetails(orders).isMock())
        .isFalse();
```

In systems with AOP proxies (`@Transactional`, `@PreAuthorize`) or multiple implementations, verify **the type exposed by the proxy** and the injection contract rather than assuming any concrete class can always be looked up via `getBeanNamesForType`.

### 7.2. Comparing Scope Against the `ApplicationModules` Model

A separate **static architecture test**:

```java
// src/test/java/com/acme/store/ModuleArchitectureTests.java
package com.acme.store;

import static org.assertj.core.api.Assertions.assertThat;

import com.acme.store.catalog.StockCatalog;
import com.acme.store.orders.OrderApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleOwnershipAndDependenciesRemainValid() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var orders = modules.getModuleByName("orders")
                .orElseThrow();
        var catalog = modules.getModuleByName("catalog")
                .orElseThrow();

        assertThat(orders.contains(OrderApplication.class))
                .isTrue();
        assertThat(catalog.contains(StockCatalog.class))
                .isTrue();

        modules.verify();
    }
}
```

Here:

- `ApplicationModules` answers **which Java types belong to which module** and whether dependencies are valid.
- `ApplicationContext` answers **which beans are registered in a running context**.
- The two sets of facts **are not identical**: a type belonging to `catalog` remains on the classpath when a `STANDALONE` test bootstraps only `orders`, and a mocked `StockCatalog` is legitimately allowed inside the test context.

**Do not replace `ApplicationModules.verify()` with `getBeanDefinitionCount()` comparisons.** Bean counts cannot detect internal package access, dependency cycles, or `allowedDependencies` violations.

### 7.3. Count Beans for Observation, Not as an Absolute Rule

```java
// Placed inside a test with @Autowired ConfigurableApplicationContext context.
int definitions =
        context.getBeanFactory().getBeanDefinitionCount();

System.out.printf(
        "scope=%s, beanDefinitions=%d%n",
        "orders-standalone", definitions);
```

`getBeanDefinitionCount()` reflects **the number of bean definitions at observation time**, which does not imply:

- All singletons have been instantiated.
- All beans were defined by application modules.
- Every bean incurs equal startup cost.
- Dropping 10 bean definitions guarantees any specific millisecond reduction.

A stronger set of criteria is **correct scope + passing business tests + controlled cold-startup measurements**.

### 7.4. Inspecting Many Beans Without Triggering Side Effects

You can use bean factory metadata to obtain **a list of definitions**:

```java
import java.util.Arrays;

String[] definitions = context.getBeanFactory()
        .getBeanDefinitionNames();

Arrays.stream(definitions)
        .filter(name -> name.contains("catalog")
                || name.contains("notification"))
        .sorted()
        .forEach(System.out::println);
```

This is a **diagnostic snippet** filtering by demo bean names. In real applications, bean names do not necessarily contain module names. When inspecting types, use `getType(..., false)` or bean definition metadata, keeping in mind `FactoryBean`, `@Bean` factory methods, proxy classes, and beans with unresolved types. Do not call `getBeansOfType(...)` across the whole context just to print a list: querying instances can **instantiate beans or trigger side effects** that you are trying to avoid.

## 8. Measuring Startup Impact Without Extrapolating from Bean Count

A meaningful experiment compares **two scopes executing the same business behavior**, avoiding simultaneous changes to stubbing, databases, and JDK versions.

### Comparison Matrix

| Test run | Scope | Intentional external beans | Required observations |
| --- | --- | --- | --- |
| A | `STANDALONE` | Mock `StockCatalog`; catalog/notifications implementations unloaded | Correct business result; marker beans absent |
| B | `DIRECT_DEPENDENCIES` | Real `catalog`; `notifications` still unloaded | Correct business result; `catalogStockAdapter` present |
| C | Separate **full application** integration test, if truly needed | Both `catalog` and `notifications` may bootstrap | For cross-module workflows, not the baseline for `orders` isolation |

Measure two distinct categories of metrics:

1. **Scope:** `getBeanDefinitionCount()`, presence/absence of marker app beans, and selected modules.
2. **Cost:** cold startup time, total test wall-clock duration, heap usage, and opened connections/infrastructure.

To observe module slicing, enable:

```properties
logging.level.org.springframework.modulith=DEBUG
logging.level.org.springframework.test.context.cache=DEBUG
```

Modulith logs show module bootstrapping and mode; TestContext cache logs tell you whether you are measuring a **cold load** or **reuse of a cached context**.

Illustrative Gradle commands:

```bash
./gradlew test \
  --tests 'com.acme.store.orders.OrdersStandaloneScopeTests' \
  --rerun-tasks --no-build-cache
```

```bash
./gradlew test \
  --tests 'com.acme.store.orders.OrdersWithCatalogScopeTests' \
  --rerun-tasks --no-build-cache
```

**Usage:** run multiple times under the same JDK, CI runner, and fork settings, recording startup logs and cache stats. `--rerun-tasks` prevents Gradle from skipping the task as up-to-date; `--no-build-cache` does not disable Spring's TestContext cache. When both tests run in the same JVM, each mode may still have its **own cache key**, so first-load and subsequent timings must be separated in analysis.

Do not add assertions like:

```java
// DO NOT USE as a quality gate on variable CI runners:
// assertThat(startupMillis).isLessThan(500);
```

**Performance conclusions are only valid with measurements.** Eliminating unneeded beans is generally a sound optimization direction, though the actual speedup depends on whether those beans initialize I/O, migrations, proxies, or only lightweight components.

### Do Not Turn Bean Reduction into an `@WebMvcTest`

`@WebMvcTest` bootstraps only the MVC slice and typically **mocks business services**. It may run faster, but it **verifies a different contract**. When a test requires the real service in `orders`, keep `@ApplicationModuleTest` with a tight, purposeful scope; never swap annotations and claim equivalent integration coverage.

## 9. Boundaries You Must Not Cross When Optimizing

| Situation | Wrong assumption | Right action |
| --- | --- | --- |
| Module test is missing `StockCatalog` bean | Immediately switch to `ALL_DEPENDENCIES` | Mock the **public API** in `STANDALONE` if real `catalog` is not the target |
| Unexpected catalog beans appear | Modulith `STANDALONE` must be broken | Inspect `@Import`, `@Bean`, custom scanning, and active mode |
| Framework beans outside `orders` package | Ban all of them for a “clean” scope | Keep infrastructure required by the contract under test |
| Context has few beans yet starts slowly | Automatically strip more modules | Profile migrations, datasources, containers, and context cache/forks |
| Test uses `@MockitoBean OrderApplication` | Still counts as module integration | Remove the intra-module mock to run the real service |
| `DIRECT_DEPENDENCIES` with mocked `StockCatalog` | Proves real `catalog` implementation works | Remove the mock so the real adapter executes |
| Disable `verifyAutomatically` | Free speedup with no side effects | Keep verification; optimize scope and test config count first |
| Drop JPA config due to slow startup | Still verifies real transactions/commits | No; tests needing a real DB should keep it or move to a scoped test type |
| Disable security filters | HTTP 200 in web test is enough | No; preserve security policies when they are part of the contract |
| Drop out-of-module event listeners | Subscribers are already covered by producer tests | No; use dedicated consumer/`Scenario` tests where needed |
| A bean is renamed during refactoring | Absence means no violation | Update scope checks by type/owner/metadata and review changes |

### An Important Limitation of Runtime Assertions

If `notifications.NotificationSender` is renamed or defined via an `@Bean` method in another configuration, `containsBean("notificationSender") == false` **can pass even though another sender bean exists**. Bean-name markers therefore fit **fixtures with fixed structure** best.

In larger projects, you can report beans using bean factory metadata correlated with `ApplicationModules.getModuleByType(...)` for resolved types. Still:

- A mocked `StockCatalog` has **`catalog` as its owner type** even though the instance is not the real adapter: treat mocks as intentional exceptions.
- `FactoryBean`, `@Bean` definitions from auto-configuration, AOP proxies, and shared modules make runtime class-package classification **imprecise**.
- Some test configuration beans belong to no application module yet remain essential.

Hence, **never enforce a rigid “zero foreign-type beans” rule**. Verify **which application implementations must not bootstrap**, alongside behavioral tests and `verify()`.

### Do Not Confuse Test Context Optimization with Production Optimization

Excluding `catalog` and `notifications` adapters from `orders STANDALONE` **does not remove them from the production application**. When booting the full application, those beans still start and must meet their own production performance targets.

**Do not use “faster module tests” to conclude production startup improved.** This is a **test-scope** optimization, not a production runtime change.

## 10. CI Quality Gates and Controlled Hands-On Exercise

### Minimum Gates

| Gate | Test | Condition |
| --- | --- | --- |
| `orders` module scope | `OrdersStandaloneScopeTests` | Real service present; `catalog` adapter and `notifications` sender absent |
| `orders` business logic | `OrdersStandaloneScopeTests` | In-stock and out-of-stock branches behave accurately |
| Integration with `catalog` | `OrdersWithCatalogScopeTests` | Real `catalog` adapter bootstrapped and use case passes |
| Static architecture | `ModuleArchitectureTests` | `ApplicationModules.verify()` reports zero violations |
| Test performance | Consistent cold-startup runs with logs/configs | Metrics compared against baseline; no hardcoded JUnit thresholds |
| DB/events/security if applicable | Dedicated module/integration tests | Never removed merely to lower bean count |

Run required suites with:

```bash
./gradlew test
```

or:

```bash
./mvnw test
```

If integration tests live in a separate task or profile, CI must **execute all required tasks**. A report claiming “all module tests passed” means little if the pipeline filters only `*Standalone*` and skips integration and architecture tests.

### Hands-On Exercise: Reduce Out-of-Scope Beans While Keeping Proof

1. Create the exact three modules `orders`, `catalog`, and `notifications` from section 2. Confirm `OrderApplication` depends solely on `StockCatalog`.
2. Run `OrdersStandaloneScopeTests`: confirm `OrderApplication` is real, `StockCatalog` is a mock, and `catalogStockAdapter` and `notificationSender` are absent.
3. Record the bean definition count via `getBeanDefinitionCount()` alongside `org.springframework.modulith=DEBUG` logs.
4. Run `OrdersWithCatalogScopeTests`: confirm the real `catalog` adapter appears, `notifications` remains absent, and the use case succeeds.
5. Compare the two contexts and cold startup times in the same environment. Treat timing results as **observed data**, not pass/fail thresholds.
6. On an **experimental branch**, add `@Import(NotificationSender.class)` to the `STANDALONE` test. Observe the `notificationSender` marker appear; remove the import and verify it disappears again.
7. Try replacing `@MockitoBean StockCatalog` with `@MockitoBean OrderApplication`. Explain why this might reduce real collaboration yet **stops protecting `orders` business logic**; restore the proper mock boundary.
8. Try `DIRECT_DEPENDENCIES` while keeping `@MockitoBean StockCatalog`. Explain why this cannot count as testing the real `catalog` implementation; restore the proper test.
9. Extend the demo with an adapter backed by a database or broker **only inside a needed integration test**. Evaluate startup, resource lifecycle, and cleanup instead of chasing bean count alone.
10. Keep `ModuleArchitectureTests` in required CI checks and document the rationale for any intentional scope exceptions.

**Completion criteria:** You can distinguish **out-of-scope application beans** from required API mocks and Spring infrastructure; write JUnit assertions proving **real `orders` service + absent `catalog`/`notifications` implementations** in `STANDALONE`; compare `DIRECT_DEPENDENCIES` running the real `catalog` implementation; catch scope leaks from `@Import`; and gather valid startup measurements before claiming improvements.

### Self-Check Questions

1. Why can't you require every bean type in `@ApplicationModuleTest(STANDALONE)` to belong to a package starting with `orders`?
2. Why is `@MockitoBean StockCatalog` valid in `STANDALONE`, whereas `@MockitoBean(enforceOverride = true)` is unsuitable for this example?
3. How does `containsBean("catalogStockAdapter") == false` differ from whether a `catalog` class exists on the classpath?
4. When switching to `DIRECT_DEPENDENCIES`, why should you remove `@MockitoBean StockCatalog` if you intend to test the real adapter?
5. How can `@Import` and an overly broad custom `@ComponentScan` cause out-of-module beans to appear?
6. Why is `getBeanDefinitionCount()` neither the count of instantiated beans nor a latency metric?
7. If a module test accumulates too many mocks from other modules, what architectural questions should you ask?
8. Why doesn't an isolated `orders` test prove that a `notifications` subscriber or real broker works?
9. When **should** an out-of-module bean be bootstrapped in a test?
10. Which CI gates must remain intact so test speed optimizations do not erode architectural boundaries or runtime behavior?

## Summary

**Reducing out-of-module-scope beans** means **eliminating application implementations unnecessary for the test goal**, not deleting every bean outside the module package. Use `@ApplicationModuleTest(STANDALONE)` to instantiate the **target module's real services**, and supply `@MockitoBean` at **external module public APIs** when isolation is needed. Verify in JUnit that required business beans exist while out-of-scope application adapters are **absent**; pair that with `ApplicationModules.verify()` to enforce dependency rules. When testing real dependent modules, switch to `DIRECT_DEPENDENCIES` and **remove mocks of the implementations under test**. At the same time, audit `@Import`, custom `@ComponentScan`, root configurations, and auto-configurations—and never equate bean count with runtime without measuring cold startup. Keep essential database, event, and security integration tests intact so performance optimization **never compromises Spring Modulith verification quality**.

### References

- [Spring Modulith 1.4 — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/1.4/testing.html)
- [Spring Modulith 1.4 — `@ApplicationModuleTest` API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith 1.4 — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/1.4.x/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith 1.4 — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/1.4/verification.html)
- [Spring Framework 6.2 — `@MockitoBean` and bean override strategy](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html)
- [Spring Framework 6.2 — Context Caching](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/ctx-management/caching.html)
- [Spring Boot 3.5 — Test Configuration and Excluding Test Configuration](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
