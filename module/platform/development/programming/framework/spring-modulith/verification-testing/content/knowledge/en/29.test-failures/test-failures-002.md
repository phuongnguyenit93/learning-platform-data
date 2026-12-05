# BeanDefinitionException in Module Tests

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, a module test can fail as soon as Spring builds the `ApplicationContext`, before even running a single assertion. A common group of errors involves **bean definitions**: duplicate bean names, conflicts during component scanning, multiple candidates of the same type, missing matching beans, or inability to instantiate an object from a registered definition.

After this lesson, you will be able to:

- Understand what a **BeanDefinition** is and distinguish between bean registration, dependency selection, and bean instantiation.
- Accurately recognize exceptions such as `BeanDefinitionOverrideException`, `ConflictingBeanDefinitionException`, `BeanDefinitionStoreException`, `NoSuchBeanDefinitionException`, `NoUniqueBeanDefinitionException`, and `BeanCreationException`.
- Read a `Failed to load ApplicationContext` stack trace, locate `Caused by`, and identify the bean name, type, configuration source, module, and bootstrap mode.
- Reproduce a duplicate bean name error when `@TestConfiguration` is imported into `@ApplicationModuleTest`, then fix it by keeping distinct names and specifying the prioritized bean.
- Choose `@Primary`, `@Qualifier`, a test double, or `BootstrapMode.DIRECT_DEPENDENCIES` according to the exact **conflict type** and testing goal.
- Avoid dangerous "quick fixes" such as enabling bean overriding globally, scanning all packages, or turning every module test into `@SpringBootTest`.
- Combine bootstrap tests with `ApplicationModules.verify()`, `PublishedEvents`, and CI quality gates to preserve both architectural boundaries and behavior.

## 1. What Group of Problems Does “BeanDefinitionException” Refer To?

In this documentation, **BeanDefinitionException** is used as a topic label for issues related to *bean definitions*. Do not assume every Spring log throws a single exception class named literally `BeanDefinitionException`. The **specific** exception class name determines the cause and the fix.

A Spring bean involves two concepts:

**Bean definition** is metadata telling Spring which bean to create: name, type/class or factory method, scope, qualifier, lazy/eager initialization, profile, and configuration conditions.

**Bean instance** is the actual object created from that definition. A bean definition can exist while the bean instance still fails to initialize because a constructor throws an error, a dependency is missing, the database fails to connect, or a property is invalid.

```mermaid
flowchart TD
    A["Read @Component, @Configuration, @Bean, @Import"] --> B["Register BeanDefinition"]
    B --> C{"Bean name conflict?"}
    C -->|"Yes"| D["Override/Conflicting BeanDefinition exception"]
    C -->|"No"| E["Resolve dependency by type/qualifier"]
    E --> F{"Exact matching bean found?"}
    F -->|"None found"| G["NoSuchBeanDefinitionException"]
    F -->|"Multiple unresolved beans"| H["NoUniqueBeanDefinitionException"]
    F -->|"Yes"| I["Create bean instance"]
    I --> J{"Constructor, @Bean, init succeeded?"}
    J -->|"No"| K["BeanCreationException and deeper cause"]
    J -->|"Yes"| L["ApplicationContext ready, JUnit test runs"]
```

Key takeaway: **duplicate bean names**, **multiple beans of the same type**, and **missing beans** are three distinct conditions. Adding `@Primary` can choose one among multiple beans of the same type, but **cannot fix two bean definitions competing for the same name** in the registry.

## 2. Classification Table of Common Exceptions

| Exception or symptom | Primary issue | First line of investigation |
| --- | --- | --- |
| `BeanDefinitionOverrideException` | Another bean name is registered when a definition already exists and overriding is disallowed | Bean name, old/new definition sources, `@TestConfiguration`, auto-configuration |
| `ConflictingBeanDefinitionException` | Component scanning detects incompatible definitions sharing the same bean name | Classes, component scan scope, and default/`@Component("...")` bean name |
| `BeanDefinitionStoreException` | Cannot read or register the bean definition as required by the framework | Metadata/config source, parsing, classpath, and deeper exception |
| `BeanDefinitionValidationException` | Bean definition is invalid according to Spring validation | Definition/factory method configuration mentioned in the log |
| `NoSuchBeanDefinitionException` | No bean matches the required type/name/qualifier for injection | Module scope, component scan, profile, conditional, test double |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type exist and Spring cannot choose a single candidate | `@Primary`, `@Qualifier`, bean names, constructor |
| `BeanCreationException` | Definition was recognized, but instance creation failed | Read `Caused by`: constructor, `@Bean`, property, DB, init |
| `UnsatisfiedDependencyException` | A bean's dependency could not be satisfied | Constructor parameter and inner `NoSuch/NoUnique/BeanCreation` cause |

The classes above do not necessarily inherit directly from one another. Some pertain to the **registration phase**, some to **lookup or autowiring**, and some to **instance initialization**. When logs merely mention "bean definition", read the **fully qualified exception class** and the exact message.

### 2.1. Two Types of “Duplicates” Easy to Confuse

**Duplicate name (same name):**

```text
Bean A: name = "discountPolicy", type = StandardDiscountPolicy
Bean B: name = "discountPolicy", type = DiscountPolicy
=> Conflict during BeanDefinition registration
```

**Duplicate type (same interface, different names):**

```text
Bean A: name = "standardDiscountPolicy", type = DiscountPolicy
Bean B: name = "testDiscountPolicy",     type = DiscountPolicy
=> Two valid BeanDefinitions; an error only occurs if injection
   needs a DiscountPolicy without a rule to pick a candidate
```

If you are facing a **duplicate name**, first rename or remove an unintended definition. If you are facing **multiple beans of the same type**, consider `@Primary` or `@Qualifier`. Do not conflate the two actions.

## 3. Reading Stack Traces by Bootstrap Phase

The following example is an **illustrative abbreviated log**, not an actual execution result. A test in the `orders` module imports a test configuration defining a bean with the same name as a production bean:

```text
java.lang.IllegalStateException:
  Failed to load ApplicationContext for
  [MergedContextConfiguration@... testClass =
   com.example.shop.orders.OrderPricingModuleTests, ...]
    at org.springframework.test.context.cache.
       DefaultCacheAwareContextLoaderDelegate.loadContext(...)

Caused by: org.springframework.beans.factory.support.
  BeanDefinitionOverrideException:
  Invalid bean definition with name 'discountPolicy' defined in
  [com.example.shop.orders.OrderPricingModuleTests$CollisionConfig]:
  Cannot register bean definition ... for bean 'discountPolicy'
  since there is already ... bound to that name
```

Reading the log:

1. `Failed to load ApplicationContext`: Spring could not build the context, so the `@Test` method has not run.
2. `BeanDefinitionOverrideException`: the error occurred at the **bean definition registration** step, not in pricing calculations or event assertions.
3. `name 'discountPolicy'`: the conflicting registry key.
4. `CollisionConfig` and the already-registered definition: two sources created the same name. Likely a test `@Bean` and a production `@Service`.
5. Next step: inspect which configurations should exist in the module test rather than rushing to edit the business service.

### 3.1. Why Does “Caused by” Matter?

An exception at the top of the log is usually a wrapper:

```text
IllegalStateException: Failed to load ApplicationContext
  Caused by: BeanDefinitionOverrideException:
      Cannot register bean definition 'discountPolicy' ...
```

In other cases, the wrapper might be `BeanCreationException`, then `UnsatisfiedDependencyException`, and finally `NoSuchBeanDefinitionException`. You must identify the **deepest type with specific details**, while reading back up the upper layers to see which bean/config led to it.

### 3.2. What Details Should You Record?

| What to record | Example | Purpose |
| --- | --- | --- |
| Test class | `OrderPricingModuleTests` | Identifies the bootstrap entry point |
| Test annotation | `@ApplicationModuleTest` | Shows only part of the application is loaded |
| Bean name | `discountPolicy` | Pinpoints the registry collision |
| Definition source 1 | `@Service("discountPolicy")` | Production bean |
| Definition source 2 | `@Bean("discountPolicy")` | Test bean |
| Specific exception | `BeanDefinitionOverrideException` | Guides the "duplicate name" fix |
| Bootstrap mode | `STANDALONE` or another mode | Checks the scope of loaded beans |

If the log contains `Suppressed:` or a failure threshold message, do not rush to treat that as the primary cause. Find the **first failed context load** and read its `Caused by` chain.

## 4. Case Study: Duplicate Bean Definition in @ApplicationModuleTest

We use a simple order pricing module. The service takes a `DiscountPolicy`, computes the discounted amount, and publishes `OrderQuoted`. The test goal is solely to verify the **event payload and module boundaries**, without requiring a real database.

Assume a Java 17+, Spring Boot, and Spring Modulith project where `com.example.shop.orders` is recognized as the `orders` application module. The Spring Boot application class lives at `com.example.shop.ShopApplication`.

Illustrative Maven test dependency; versions should be managed through a Spring Modulith BOM compatible with Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

### 4.1. Public Contract and Production Implementation

File `src/main/java/com/example/shop/orders/DiscountPolicy.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public interface DiscountPolicy {

    BigDecimal discountFor(UUID orderId);
}
```

File `src/main/java/com/example/shop/orders/StandardDiscountPolicy.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service("discountPolicy")
public class StandardDiscountPolicy implements DiscountPolicy {

    @Override
    public BigDecimal discountFor(UUID orderId) {
        return BigDecimal.ZERO;
    }
}
```

The `@Service("discountPolicy")` annotation registers the bean with the explicit name `discountPolicy`. This is the default production bean, returning a discount of 0 in this example.

File `src/main/java/com/example/shop/orders/OrderQuoted.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderQuoted(
        UUID orderId,
        BigDecimal payableAmount) {
}
```

File `src/main/java/com/example/shop/orders/OrderPricingService.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPricingService {

    private final DiscountPolicy discountPolicy;
    private final ApplicationEventPublisher publisher;

    public OrderPricingService(
            DiscountPolicy discountPolicy,
            ApplicationEventPublisher publisher) {
        this.discountPolicy = discountPolicy;
        this.publisher = publisher;
    }

    public void quote(UUID orderId, BigDecimal baseAmount) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(baseAmount, "baseAmount");

        if (baseAmount.signum() < 0) {
            throw new IllegalArgumentException(
                    "baseAmount must not be negative");
        }

        BigDecimal discount = Objects.requireNonNull(
                discountPolicy.discountFor(orderId),
                "discount");

        if (discount.signum() < 0
                || discount.compareTo(baseAmount) > 0) {
            throw new IllegalArgumentException(
                    "Invalid discount");
        }

        publisher.publishEvent(new OrderQuoted(
                orderId, baseAmount.subtract(discount)));
    }
}
```

`OrderPricingService` only needs the public `DiscountPolicy` interface; it does not need to know which class implements the interface in production or tests.

### 4.2. Test Configuration Causing a Name Collision

Suppose the test author wants to simulate a fixed discount of 10 units and creates:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
@Import(OrderPricingCollisionTests.CollisionConfig.class)
class OrderPricingCollisionTests {

    @TestConfiguration(proxyBeanMethods = false)
    static class CollisionConfig {

        @Bean("discountPolicy")  // Same name as the production @Service!
        DiscountPolicy fixedDiscountPolicy() {
            return orderId -> new BigDecimal("10.00");
        }
    }

    @Test
    void shouldPublishQuote() {
        // Will not reach here if ApplicationContext fails.
    }
}
```

In the illustrated context:

```text
BeanDefinition 1:
  name: discountPolicy
  source: @Service("discountPolicy") StandardDiscountPolicy

BeanDefinition 2:
  name: discountPolicy
  source: @Bean("discountPolicy") CollisionConfig.fixedDiscountPolicy()

=> Same bean name in the same registry
```

When bean definition overriding is disallowed, Spring may throw `BeanDefinitionOverrideException` during context bootstrap. Spring Boot's usual default is to **disallow bean definition overriding**, though projects can change this setting and framework versions may produce different wording. The core of the error is that **two sources are trying to register the same name**, not that two discount values coexist.

> Putting `@Primary` on `@Bean("discountPolicy")` **does not resolve duplicate names**. `@Primary` helps choose among candidates during autowiring, whereas the name collision already happened **before** that step.

## 5. Proper Fix: Distinct Test Bean Name and @Primary

If the test goal is to apply a custom discount policy without colliding with the production bean, give the test bean a **different name** and mark it as the preferred candidate.

File `src/test/java/com/example/shop/orders/OrderPricingModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrderPricingModuleTests.FixedDiscountConfig.class)
class OrderPricingModuleTests {

    @Autowired
    OrderPricingService pricing;

    @TestConfiguration(proxyBeanMethods = false)
    static class FixedDiscountConfig {

        @Bean("testDiscountPolicy")
        @Primary
        DiscountPolicy fixedDiscountPolicy() {
            return orderId -> new BigDecimal("10.00");
        }
    }

    @Test
    void publishesQuoteUsingControlledDiscount(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();

        pricing.quote(orderId, new BigDecimal("100.00"));

        var quoted = events.ofType(OrderQuoted.class)
                .matching(event -> orderId.equals(event.orderId()));

        assertThat(quoted)
                .hasSize(1)
                .allSatisfy(event ->
                        assertThat(event.payableAmount())
                                .isEqualByComparingTo("90.00"));
    }
}
```

After the fix:

| Bean name | Type used for injection | Role |
| --- | --- | --- |
| `discountPolicy` | `DiscountPolicy` | Production implementation returning 0 |
| `testDiscountPolicy` | `DiscountPolicy` | Test implementation returning 10, with `@Primary` |

There is no longer a **name** collision. Since `OrderPricingService` injects by `DiscountPolicy` without a qualifier, `@Primary` selects `testDiscountPolicy` in the test context. `PublishedEvents` then verifies that the service publishes `OrderQuoted` for the right order with a remaining amount of 90.

### 5.1. What Does This Test Prove?

It proves:

1. Spring can build the module test with both the production bean and the test bean having **distinct names**.
2. The `DiscountPolicy` dependency in `OrderPricingService` selects the prioritized test bean.
3. When a discount of 10 is applied, the `OrderQuoted` event has the exact `payableAmount`.

It **does not** prove that the production `StandardDiscountPolicy` computes correctly. To verify the real implementation, write a dedicated unit test or an integration test that does not replace it with a test bean.

### 5.2. When to Use @Qualifier Instead of @Primary?

`@Qualifier` is the right choice when a consumer wants a **specific** bean by name. Illustrative example:

```java
public OrderPricingService(
        @Qualifier("discountPolicy") DiscountPolicy discountPolicy,
        ApplicationEventPublisher publisher) {
    this.discountPolicy = discountPolicy;
    this.publisher = publisher;
}
```

The snippet above only illustrates the constructor; you need to import `org.springframework.beans.factory.annotation.Qualifier` and the actual classes. If production code has a `discountPolicy` qualifier, adding `@Primary` to a test bean named `testDiscountPolicy` will not automatically redirect injection to the test bean; the narrower qualifier usually determines the candidate. In that case, design an **intentional dependency substitution point** and check how your framework/version supports test bean overrides.

Do not add a qualifier to production code solely to make tests pass if business logic does not truly intend to depend on a specific bean name.

### 5.3. When You Need to Replace the Real Bean Completely

Some stacks provide test APIs to **replace a bean** in the context (for example `@MockitoBean` in corresponding Spring Framework versions or `@MockBean` in older Spring Boot projects). These mechanisms have dedicated test override semantics, **not equivalent** to arbitrarily defining another `@Bean` with the same name.

Before using them, check your Spring Boot/Spring Framework version, test dependencies, and test objective. A mock is appropriate for boundaries outside the test's scope; it is inappropriate if you are trying to verify the real implementation of the mocked bean itself.

## 6. NoUniqueBeanDefinitionException: Same Type, Different Names

Suppose two implementations are both registered:

```java
@Component("standardDiscount")
class StandardDiscount implements DiscountPolicy {
    // ...
}

@Component("vipDiscount")
class VipDiscount implements DiscountPolicy {
    // ...
}
```

This is an **illustrative snippet**; methods/interfaces and imports must be added in a real project. The two bean definitions **do not share the same name**, so the registry can accept both. However, if a service injects `DiscountPolicy` without `@Primary`/`@Qualifier` or another disambiguation rule, Spring may report:

```text
Caused by: org.springframework.beans.factory.NoUniqueBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.orders.DiscountPolicy' available:
  expected single matching bean but found 2:
  standardDiscount,vipDiscount
```

The fix depends on the contract:

- One implementation is the default for the entire module → intentionally use `@Primary`.
- One consumer needs specifically the `vipDiscount` policy → use `@Qualifier("vipDiscount")`.
- A consumer actually needs both policies → inject a collection/map and write explicit selection logic.
- Two beans should not coexist in the same profile → fix `@Profile`/`@Conditional`/test configuration.

**Do not enable `spring.main.allow-bean-definition-overriding=true` to fix `NoUniqueBeanDefinitionException`.** That flag governs **definition name** collisions and does not resolve multiple differently named beans of the same type.

## 7. ConflictingBeanDefinitionException: Component Scanning Errors

Another case is when two classes in different packages share the same inferred or explicit bean name.

```java
// Module orders
package com.example.shop.orders.internal;

@Component("orderMapper")
class OrderMapper {
    // ...
}
```

```java
// Module billing
package com.example.shop.billing.internal;

@Component("orderMapper")
class OrderMapper {
    // ...
}
```

These two snippets are **descriptions of component registration**, not complete Java examples for a specific project. If both packages are component-scanned into the same context and the definitions are incompatible, Spring may throw `ConflictingBeanDefinitionException` or a related bean-definition error.

In `@ApplicationModuleTest`, this error may only surface when:

1. A test expands from `STANDALONE` to `DIRECT_DEPENDENCIES`/`ALL_DEPENDENCIES`.
2. A new `@ComponentScan` accidentally scans too broadly.
3. An `@Import` brings in an extra configuration/module containing a bean with the same name.
4. Production and test have two configurations using the same bean name.

**Better fix:** give beans distinct, meaningful names or design an appropriate component scan scope. **Do not default** to enabling overriding so "last bean wins", because registration order is not a reliable contract for business functionality.

### 7.1. Default Names Can Collide

For unnamed `@Component`/`@Service` annotations, Spring typically derives the bean name from the class name (for example `StockGateway` → `stockGateway`). Two classes with the same simple name in two packages can still derive the exact same bean name.

Therefore, when reading the log, look up the **fully qualified class name** of both definitions. Looking only at `orderMapper` will not tell you whether it comes from `orders` or `billing`.

## 8. NoSuchBeanDefinitionException in Module Tests

Not all bean errors are caused by **duplicates**. Especially with `@ApplicationModuleTest`, **missing beans** can occur because the module test does not start dependent modules.

Suppose:

```text
orders.OrderCheckoutService
  └── needs inventory.StockAvailability (public interface)
        └── implementation in inventory.internal.DatabaseStockAvailability
```

If the `orders` test uses `@ApplicationModuleTest` in `STANDALONE` mode, beans from the `inventory` module might not be started. The log might look like:

```text
Failed to load ApplicationContext ...
Caused by: UnsatisfiedDependencyException:
  Error creating bean with name 'orderCheckoutService':
  Unsatisfied dependency expressed through constructor parameter 0
Caused by: NoSuchBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.inventory.StockAvailability' available
```

This is a **missing bean due to bootstrap scope**, not an overridden bean definition. Ways to handle it:

| Test goal | Option | Reason |
| --- | --- | --- |
| Only verify `orders` calls the dependency API and publishes the right event | Use a stub/test double for public `StockAvailability` | Isolates module, fast test |
| Verify real integration with `inventory` | `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` when the dependency is validly modeled | Bootstraps related modules |
| Verify end-to-end across multiple modules | Integration test with required modules/infrastructure | Covers cross-module wiring, data, transactions |
| Implementation is in the right module yet still missing | Check `@Component`/`@Bean`/`@Profile`/`@Conditional` | The bean might not be registered |

Do not pick `DIRECT_DEPENDENCIES` solely to "avoid mocking", and do not mock `inventory` if integration with inventory itself is what you are verifying.

### 8.1. Choosing the Right Bootstrap Mode

Spring Modulith provides bootstrap modes used with `@ApplicationModuleTest` such as `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES`. A wider scope brings in more definitions and therefore **can expose duplicate name, profile, database, or classpath errors** that a small module test does not encounter.

A wider mode failing the context does not prove the narrower mode "missed a bug": each mode tests **a different scope**. Choose the scope according to the contract, then fix real conflicts belonging to that scope.

## 9. BeanCreationException: Registered, Yet Instantiation Fails

Bean names do not collide and dependencies can be selected, yet creating the instance can still fail:

```text
Failed to load ApplicationContext ...
Caused by: BeanCreationException:
  Error creating bean with name 'entityManagerFactory' ...
Caused by: org.hibernate.tool.schema.spi.SchemaManagementException:
  Schema-validation: missing table [orders]
```

Here the issue is not a duplicate bean definition. Spring already reached infrastructure initialization and hit a schema error.

Common causes:

| Deeper error | Cause to check | Avoid |
| --- | --- | --- |
| `Cannot load driver class` | JDBC driver missing/wrong classpath | Do not change bean names arbitrarily |
| `Connection refused` | Datasource URL/port, DB service, Testcontainers | Do not mock repositories when DB integration is needed |
| `FlywayException` or `LiquibaseException` | Bad migration/inconsistent ordering | Do not disable migrations just to turn tests green |
| `Could not resolve placeholder` | Missing test profile/property | Do not change the whole context aimlessly |
| `BeanCurrentlyInCreationException` | Circular bean dependency, possibly across modules | Do not enable circular references globally |
| `Not a managed type` | Entity not managed by JPA | Check `@Entity` and entity scan scope |
| `NoSuchMethodError`/`NoClassDefFoundError` | Incompatible dependency/version/classpath | Do not confuse with `@Primary` errors |

A `BeanCreationException` may wrap an `IllegalArgumentException` from your application's own constructor or `@PostConstruct`. In that case, the first stack frame in your project package and the specific exception message are far more informative than dozens of framework stack frames.

## 10. Test Configuration, Properties, and Profiles Can Alter the Registry

### 10.1. @TestConfiguration and @Import

`@TestConfiguration` lets you define beans for tests, but does not automatically guarantee those beans will not clash with production beans. When importing a test configuration via `@Import`, check:

- Does the bean name already exist in the context?
- Do you want to **add** a bean or genuinely **replace** a bean?
- Does the test bean run under the right profile/scope?
- Are multiple test configs imported via different paths?
- Does the project have conventions around qualifiers/primary beans?

If you just need a fake implementation, a distinct name + `@Primary` is usually clearer than registering a `@Bean` with the same name as production. If you genuinely need replacement, use a test override mechanism supported by your framework/version.

### 10.2. @Profile and @Conditional

For example:

```java
@Profile("prod")
@Service("discountPolicy")
class ProductionDiscountPolicy implements DiscountPolicy {
    // ...
}
```

If the test runs with the `test` profile, the production bean may **not be registered** and the problem turns into a missing bean rather than a conflict. Some beans are controlled by `@ConditionalOnProperty` or `@ConditionalOnMissingBean`; configuration/condition evaluation order and context can affect the final bean.

Record the **active profiles** and relevant properties when analyzing logs. Do not enable the production profile just to pull a bean into a test if doing so accidentally activates real gateways, databases, or credentials.

### 10.3. Why Enabling allow-bean-definition-overriding Is a Weak Approach

A setting commonly tried when hitting collisions:

```properties
spring.main.allow-bean-definition-overriding=true
```

It allows later definitions to overwrite earlier ones of the same name, depending on registration mechanism and version. However, there are three risks:

1. **Hides accidental name collisions:** another module or test configuration can silently replace a critical bean.
2. **Makes it hard to tell which bean is active:** behavior can depend on registration order and auto-config conditions.
3. **Creates false passes:** tests no longer verify real production wiring.

Only use bean overriding when the project has an explicit, verified, and tightly scoped overriding strategy. In the `CollisionConfig` example, the preferred fix is to **rename the bean and select the intended implementation**, not flip a global flag.

## 11. Do Not Confuse BeanDefinition Failures with Architecture Verification

Spring Modulith verifies the **dependency graph between application modules** using `ApplicationModules.verify()`. An architecture test can be written as:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void modulesFollowDependencyRules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative name for the project's root Spring Boot class; you must use your actual application class.

| Question | How to verify |
| --- | --- |
| Do two modules have cyclic dependencies or invalid internal package access? | `ApplicationModules.verify()` |
| Does the context have duplicate bean names? | Spring bootstrap/bean definition registry |
| Does the constructor receive the right dependency by type/qualifier? | `@ApplicationModuleTest` or integration test |
| Does the service publish an event with the right payload? | `PublishedEvents` after the context initializes |
| Does the listener handle post-commit/async work? | `Scenario`, appropriate transaction/integration test |
| Does the database update successfully? | Repository assertions after commit |

**There is no guarantee that “passing architecture verification means all bean definitions are valid”.** The module graph can be valid while two imported `@Bean`s still collide on name; conversely, the Spring context can start while a consumer module still accesses another module's internal implementation and gets caught by the architecture gate.

## 12. Repeatable Debugging Workflow

When a module test reports `Failed to load ApplicationContext`, follow these steps:

### Step 1 — Identify the test and bootstrap mode

Record the test class, package, `@ApplicationModuleTest` annotation, `mode` if set, `@Import`, active profiles, and test properties. Do not start with repetitive Spring stack frames.

### Step 2 — Find the root error in the first bootstrap attempt

Read every relevant `Caused by` and identify the most specific exception: `Override`, `Conflicting`, `NoSuch`, `NoUnique`, or `BeanCreation`. If the log states `ApplicationContext failure threshold (...) exceeded`, find the **earlier failed context load**; the threshold message is usually just a consequence of context caching.

### Step 3 — List the involved definitions

For a duplicate name, record:

```text
bean name: discountPolicy
definition A: @Service in StandardDiscountPolicy
definition B: @Bean in CollisionConfig
test mode: STANDALONE
```

If there are multiple candidates of the same type, list the candidate bean names, `@Primary`, `@Qualifier`, and the injection point. If a bean is missing, record the required type and the module owning the implementation.

### Step 4 — Determine whether it is intentional test wiring or a production bug

For example, a test config having `@Bean("discountPolicy")` colliding with a production name can be fixed in **test source**. But if two production modules both use `@Component("orderMapper")` and are loaded together in the full application, fix **production naming/scanning**, not just an annotation in tests.

### Step 5 — Choose the right fix for the error type

| Error type | Preferred change |
| --- | --- |
| Duplicate **bean name** | Rename/remove the duplicate definition, fix import/scan scope |
| Multiple beans of the same type | `@Primary`, `@Qualifier`, or injection design |
| Missing bean due to module scope | Stub the public dependency or bootstrap the related module |
| Missing bean due to profile/property | Provide appropriate test configuration or adjust conditions |
| Cannot instantiate instance | Fix the constructor/config/DB/JPA cause |
| Dependency cycle | Fix bean/module design; do not enable circular references by default |

### Step 6 — Re-run the smallest test

When allowed to execute tests in the project, run **the exact test class** first. Illustrative commands:

```bash
./mvnw -Dtest=OrderPricingModuleTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.orders.OrderPricingModuleTests" --stacktrace
```

These commands are merely a guide; this lesson does not claim tests/builds were executed. If the context goes green yet the `OrderQuoted` assertion still fails, inspect `DiscountPolicy` logic and the payload — that is a **behavioral failure** after bootstrap.

### Step 7 — Expand to related gates

After fixing bean naming/selection, run architecture tests, related module tests, and integration tests sharing the dependency when supported by your pipeline. Changing a bean name can affect consumers using `@Qualifier` or referencing bean names in configuration.

### Step 8 — Document the root cause and prevention

In your pull request or CI failure note, record:

- Bean name/type and the two conflicting definition sources.
- The minimal change made and why.
- Whether the module bootstrap scope changed.
- Why the test double fits the boundary under test.
- Re-run results for the module test and architectural quality gate.

## 13. Quick Investigation Decision Tree

```mermaid
flowchart TD
    A["Failed to load ApplicationContext"] --> B["Read Caused by in the first load"]
    B --> C{"Root error type?"}
    C -->|"BeanDefinitionOverride"| D["Same bean name: find both registration sources"]
    C -->|"ConflictingBeanDefinition"| E["Check component name + component scan"]
    C -->|"NoUniqueBeanDefinition"| F["Multiple candidates of same type: Primary/Qualifier"]
    C -->|"NoSuchBeanDefinition"| G["Missing bean: scope/profile/condition/test double"]
    C -->|"BeanCreation"| H["Init/constructor/DB/property deeper cause"]
    C -->|"Other"| I["Read specific exception and config source"]
    D --> J["Fix the cause, do not blindly enable overriding"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Re-run module test"]
    K --> L["Run architecture + integration gate"]
```

Do not apply one branch's remedy to every error. Specifically, `@Primary` does not remove duplicate names, `@ComponentScan` does not fix broken migrations, and `@SpringBootTest` does not guarantee a valid module dependency graph.

## 14. Common Anti-Patterns

### 14.1. Stopping at Failed to load ApplicationContext

The outer wrapper message does not distinguish overriding, missing beans, or database errors. Read `Caused by` and bean metadata.

### 14.2. Adding @Primary to Two Beans with the Same Name

`@Primary` is only evaluated after the registry holds valid bean definitions. For `BeanDefinitionOverrideException`, you must resolve the **name collision**.

### 14.3. Enabling Overriding Application-Wide to Turn Tests Green

This can mask naming mistakes and let a different bean win unintentionally. If overriding is used for a specific reason, constrain it and verify the final active bean.

### 14.4. Switching Every Module Test to @SpringBootTest

A broader context pulls in extra beans and migrations; it can slow down tests or create new collisions while losing the focus of `@ApplicationModuleTest`.

### 14.5. Mocking the Very Thing Under Test

A test meant to verify `StandardDiscountPolicy` logic should not replace that policy with a stub inside that same test. Testing `OrderPricingService`'s contract with a test policy makes sense, while the production policy needs its own tests.

### 14.6. Ignoring Automatically Derived Bean Names

Two classes with the same simple name in two modules can produce identical bean names when scanned into the same context. Check the fully qualified package of both.

### 14.7. Editing Event Logic Before the Context Can Even Start

`PublishedEvents`, `Scenario`, and AssertJ assertions do not run if `ApplicationContext` fails at bootstrap. Bring the context to a healthy state first, then evaluate event contracts.

## 15. Quality Gates in CI

The goal of **Spring Modulith Verification & Testing** is to prevent both **wiring/runtime** errors and **architectural** and **event-behavior** errors. Therefore, a strong pipeline should include complementary verification layers:

| Gate | What does it prove? | Symptom when failing |
| --- | --- | --- |
| `ApplicationModules.verify()` | Module dependencies and public API boundaries are valid | Reports module dependency violation |
| `@ApplicationModuleTest` | Module context and dependencies wire properly | `BeanDefinitionOverrideException`, `NoSuchBeanDefinitionException` |
| `PublishedEvents` assertions | Events have the right type, count, and payload | `AssertionError` after context starts |
| `Scenario` / async listener tests | Resulting events or post-processing state are observed | Timeout/matching/transaction |
| Persistence integration tests | Real JPA/migrations/commit/side effects | `BeanCreationException`/SQL/DB assertions |

In CI:

1. Retain long enough stack trace logs to show the **first failure**, bean name, definition sources, and `Caused by`.
2. Run module tests with narrow scope so bean errors are easy to isolate; expand integration tests when justified.
3. Name test beans intentionally; never use global overriding as a "fix everything" switch.
4. Use appropriate fixtures and profiles; avoid pulling real production connections into tests unless required.
5. Whenever changing `@Import`, `@ComponentScan`, or bootstrap mode, re-run architecture tests and affected context tests.

A valuable quality gate does more than just report "red"—it helps distinguish **duplicate definitions**, **missing dependencies**, **instantiation failures**, and **business assertion failures**.

## 16. Practice Exercises

Try the following scenarios based on `DiscountPolicy`, `OrderPricingService`, and `OrderPricingModuleTests`:

1. **Reproduce duplicate name:** use `CollisionConfig` with `@Bean("discountPolicy")`. Predict the cause before reading the `BeanDefinitionOverrideException` log when overriding is disallowed.
2. **Intentional fix:** rename the bean to `testDiscountPolicy` and add `@Primary`. Verify that the `OrderQuoted` event has an amount of 90.00.
3. **The @Primary mistake:** keep both definitions named `discountPolicy` and only add `@Primary` to the test bean. Explain why this still fails to resolve the registration collision.
4. **Multiple beans for the same interface:** create two `DiscountPolicy` beans with different names and omit `@Primary`. Analyze `NoUniqueBeanDefinitionException` and fix it with an appropriate selection rule.
5. **Missing bean by scope:** move the policy implementation to a dependent module and run `@ApplicationModuleTest` as `STANDALONE`. Choose between stubbing the public interface and `DIRECT_DEPENDENCIES` according to the goal.
6. **Overly broad component scan:** place two components in different packages with the same bean name; observe the failure when both are scanned. Rename them meaningfully instead of enabling overriding.
7. **Profiles:** restrict the production policy with `@Profile("prod")`; run with the `test` profile to see the effect on the registry. Fix the test configuration cleanly without arbitrarily enabling the production profile.
8. **Database:** inject a repository into the service and simulate a datasource error. Read `Caused by` to distinguish the DB error from duplicate definitions.
9. **Architecture gate:** write `ApplicationModules.verify()` and explain why passing module test bootstrap alone is insufficient to prove valid cross-module dependencies.

**Completion criteria:** the learner names the exact exception, identifies bean names/types and definition sources, applies the fix at the right phase, avoids using `@Primary` for name collisions, and never silences warnings at the expense of module boundaries.

## 17. Self-Check Questions

**Question 1.** Two `@Bean`s share the name `discountPolicy` in the same context, with overriding disallowed. Which exception should you expect?

**Answer:** A definition registration error such as `BeanDefinitionOverrideException`. Inspect both sources registering the same bean name.

**Question 2.** Does adding `@Primary` to a test bean with the same name fix `BeanDefinitionOverrideException`?

**Answer:** No. `@Primary` selects a candidate during autowiring, whereas the duplicate name error occurs during registration. You must rename, remove the duplicate definition, or use an intentional override mechanism.

**Question 3.** Two `DiscountPolicy` beans exist named `standardDiscount` and `vipDiscount`, with no qualifier/primary. Is this a duplicate bean name?

**Answer:** No. The two definitions have different names; if Spring cannot select a candidate at an injection point, that is a `NoUniqueBeanDefinitionException` problem.

**Question 4.** An `orders` test using `@ApplicationModuleTest` lacks a public interface bean from `inventory`. Should you necessarily enable `spring.main.allow-bean-definition-overriding`?

**Answer:** No. This is a **missing bean** scenario, likely because `STANDALONE` does not bootstrap dependent modules. Use a test double or an appropriate integration mode.

**Question 5.** `BeanCreationException` for `entityManagerFactory` has a cause about a missing table in the schema. Will renaming the bean help?

**Answer:** No. The definition exists, but initializing JPA infrastructure failed; fix the schema/migrations or test database configuration.

**Question 6.** Why can `ApplicationModules.verify()` pass while an `@ApplicationModuleTest` still fails due to a duplicate bean name?

**Answer:** Architecture verification checks inter-module dependency rules, whereas a duplicate name is a registry issue during context initialization. The two checks guard different aspects.

**Question 7.** The end of the log states `ApplicationContext failure threshold exceeded`; should you treat that as the root cause?

**Answer:** No. It usually indicates the framework skipped retrying a context configuration that already failed. Find the first load attempt and its `Caused by` chain.

## Conclusion

To handle **`BeanDefinitionException` in module tests**, first determine whether the failure occurs during **definition registration**, **dependency resolution**, or **instance initialization**. `BeanDefinitionOverrideException` usually indicates a duplicate **bean name**; `NoUniqueBeanDefinitionException` indicates multiple candidates of the same **type**; `NoSuchBeanDefinitionException` indicates a missing dependency; `BeanCreationException` requires reading the constructor, configuration, or database cause. With Spring Modulith, carefully inspect `@ApplicationModuleTest` scope, `@TestConfiguration` sources, and bootstrap mode; fix issues with distinct bean names, targeted `@Primary`/`@Qualifier`, or proper test doubles instead of enabling global overriding. Once the context starts up, use `PublishedEvents`, `Scenario`, and `ApplicationModules.verify()` so CI quality gates protect both behavior and architectural boundaries.

## References

- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework Reference — Fine-tuning annotation-based autowiring with @Primary or @Fallback](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-primary.html)
- [Spring Framework Reference — Fine-tuning autowiring with qualifiers](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-qualifiers.html)
- [Spring Framework Javadoc — BeanDefinitionOverrideException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/support/BeanDefinitionOverrideException.html)
- [Spring Framework Javadoc — ConflictingBeanDefinitionException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/annotation/ConflictingBeanDefinitionException.html)
- [Spring Framework Javadoc — NoUniqueBeanDefinitionException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/NoUniqueBeanDefinitionException.html)
- [Spring Framework Reference — Context Failure Threshold](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/failure-threshold.html)
