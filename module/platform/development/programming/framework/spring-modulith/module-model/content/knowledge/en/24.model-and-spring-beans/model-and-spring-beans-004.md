# Bean Implementations in the Internal Package

In a modular monolith, a module often needs to provide a service to other modules while keeping its implementation details internal. Spring allows placing a Spring bean's implementation in an internal package and registering it via component scanning. Spring Modulith continues to treat that sub-package as an implementation part of the module; consuming modules should depend on the published API type rather than directly on the implementation class.

This organization allows teams to change algorithms, adapters, or bean configurations without forcing other modules to know internal details. This lesson covers how to place interfaces and implementations, how Spring creates beans, how other modules inject dependencies, and how to verify boundaries with Spring Modulith.

## 1. Distinguishing the Module API from the Internal Package

Spring Modulith models application modules based on Java packages. A module typically has its own root package. Public types residing directly in the root package form the module's default API. Sub-packages are treated as internal unless intentionally published, such as with a named interface.

For example, the `pricing` module has the structure:

```text
com.acme.shop
├── ShopApplication.java
├── pricing
│   ├── PricingPolicy.java
│   └── internal
│       ├── DefaultPricingPolicy.java
│       └── PricingConfiguration.java
└── order
    └── internal
        └── CheckoutService.java
```

In this structure:

- `com.acme.shop.pricing` is the root package of the `pricing` module. `PricingPolicy` is the API type that other modules can use.
- `com.acme.shop.pricing.internal` contains the module's own implementation and configuration. Types here do not belong to the default API.
- `com.acme.shop.order` is another module. It can depend on the `PricingPolicy` API if the order business logic requires pricing calculations.

The word `internal` is just a team package naming convention. What makes a package internal in the Spring Modulith model is its position in the module structure and the fact that the team has not published that package as a named interface. Naming a package `internal` alone does not create a runtime security mechanism.

## 2. Placing the Interface in the API and the Implementation in Internal

Suppose the `pricing` module provides the ability to calculate the final price from an order subtotal. Declare the contract in the root package:

```java
package com.acme.shop.pricing;

import java.math.BigDecimal;

public interface PricingPolicy {

    BigDecimal calculate(BigDecimal subtotal);
}
```

The implementation class resides in the `internal` package:

```java
package com.acme.shop.pricing.internal;

import com.acme.shop.pricing.PricingPolicy;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.math.RoundingMode;

@Component
public final class DefaultPricingPolicy implements PricingPolicy {

    private static final BigDecimal TAX_RATE = new BigDecimal("0.10");

    @Override
    public BigDecimal calculate(BigDecimal subtotal) {
        return subtotal.multiply(BigDecimal.ONE.add(TAX_RATE))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

`DefaultPricingPolicy` is a Spring bean thanks to `@Component`. This class implements the `PricingPolicy` contract, yet it is placed in the internal package. Other modules only need to know the `calculate` method and the public data types the contract uses.

When pricing rules change, the team can replace `DefaultPricingPolicy` with another implementation, such as `PromotionAwarePricingPolicy`, without modifying the `order` module, as long as the `PricingPolicy` contract continues to satisfy callers' needs.

## 3. How Does Spring Register Beans in an Internal Package?

Spring Modulith models module boundaries; Spring Framework is responsible for creating and managing beans. With the package structure above, if the Spring Boot application class is in `com.acme.shop`, default component scanning starts from that package and scans sub-packages. Therefore, `DefaultPricingPolicy` in `com.acme.shop.pricing.internal` is discovered and registered as a bean.

Example startup class:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

`@SpringBootApplication` includes component scanning configuration based on the application class's package. Placing this class in the appropriate root package allows Spring to discover components across modules and sub-packages.

That means a bean can still be created by Spring and injected into other beans even though the implementation class resides in an internal package. Being internal is an architectural rule about how modules are allowed to depend on one another; it does not mean Spring skips that package during component scanning.

If the project uses `@ComponentScan` with custom `basePackages`, include filters, or exclude filters, verify that the configuration covers the implementation package. The module model analyzed by Spring Modulith and the actual set of beans created by Spring must align with each other.

## 4. Consuming Modules Inject Only the API Type

The `order` module needs to calculate pricing during checkout. Its service receives `PricingPolicy` via constructor:

```java
package com.acme.shop.order.internal;

import com.acme.shop.pricing.PricingPolicy;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;

@Service
public class CheckoutService {

    private final PricingPolicy pricingPolicy;

    public CheckoutService(PricingPolicy pricingPolicy) {
        this.pricingPolicy = pricingPolicy;
    }

    public BigDecimal calculateOrderTotal(BigDecimal subtotal) {
        return pricingPolicy.calculate(subtotal);
    }
}
```

Spring finds a bean that satisfies the `PricingPolicy` type and injects it into `CheckoutService`. In this example, `DefaultPricingPolicy` is the matching implementation. The `order` module only references `com.acme.shop.pricing.PricingPolicy`, so its architectural dependency points to the public API of the `pricing` module.

When writing code for a consuming module, avoid directly importing the implementation:

```java
// Avoid: depending on internal implementation details.
import com.acme.shop.pricing.internal.DefaultPricingPolicy;

// Prefer: depending on the public contract.
import com.acme.shop.pricing.PricingPolicy;
```

If `CheckoutService` accepts `DefaultPricingPolicy` in its constructor, the `order` module depends on an internal type. Having the `public` modifier in Java does not make that class part of the Spring Modulith API. `public` controls Java language visibility; Spring Modulith applies additional rules for packages and module boundaries.

## 5. Keeping Collaborating Beans Inside the Same Module

An implementation may need several additional internal beans, such as a tax rate configuration reader or a promotion applier. These collaborators can reside in the same `internal` package and be injected via constructor:

```java
package com.acme.shop.pricing.internal;

import org.springframework.stereotype.Component;

import java.math.BigDecimal;

@Component
public class TaxRateProvider {

    public BigDecimal currentRate() {
        return new BigDecimal("0.10");
    }
}
```

The following snippet illustrates an alternative implementation to `DefaultPricingPolicy` from the previous section. When choosing this implementation, ensure only one `PricingPolicy` bean is registered by removing or disabling the other bean:

```java
package com.acme.shop.pricing.internal;

import com.acme.shop.pricing.PricingPolicy;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;
import java.math.RoundingMode;

@Component
public final class ConfigurablePricingPolicy implements PricingPolicy {

    private final TaxRateProvider taxRateProvider;

    public ConfigurablePricingPolicy(TaxRateProvider taxRateProvider) {
        this.taxRateProvider = taxRateProvider;
    }

    @Override
    public BigDecimal calculate(BigDecimal subtotal) {
        return subtotal.multiply(BigDecimal.ONE.add(taxRateProvider.currentRate()))
                .setScale(2, RoundingMode.HALF_UP);
    }
}
```

Beans within the same module can collaborate through internal types. What must be preserved is that other modules do not have to import `TaxRateProvider` or `ConfigurablePricingPolicy` to complete their work. Only contracts needed by callers should appear in the API.

In a real application, you should not simultaneously register `DefaultPricingPolicy` and `ConfigurablePricingPolicy` as two beans implementing `PricingPolicy` without a clear bean selection mechanism. The second example illustrates an alternative implementation; the team can remove `@Component` from the old implementation, use `@Primary`, `@Qualifier`, or configure beans according to the designed selection policy.

## 6. When Is `@Bean` Needed Instead of `@Component`?

If an implementation needs to be created by a factory method, or if a stereotype cannot be placed directly on the class, the module can declare the bean in an internal configuration class:

```java
package com.acme.shop.pricing.internal;

import com.acme.shop.pricing.PricingPolicy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class PricingConfiguration {

    @Bean
    PricingPolicy pricingPolicy(TaxRateProvider taxRateProvider) {
        return new ConfigurablePricingPolicy(taxRateProvider);
    }
}
```

The configuration class and factory method still reside in the internal package. The `@Bean` method declares its return type as the `PricingPolicy` contract, making it clear what bean the module provides. `TaxRateProvider` and `ConfigurablePricingPolicy` remain implementation details of the `pricing` module. If registering `ConfigurablePricingPolicy` via this factory method, remove `@Component` from the class itself and disable `DefaultPricingPolicy` so only one `PricingPolicy` bean remains.

Choose `@Component` when the class self-describes its bean role and can be discovered by component scanning. Choose `@Bean` when you need control over instantiation, parameter configuration, or registering an object from an external library. Both approaches can be used in an internal package; what matters is keeping the module API clear and ensuring the Spring configuration is actually scanned.

## 7. Verifying Modules Do Not Access Internal Implementations

After organizing the API and implementation, use Spring Modulith to check the module structure. A basic architectural test can call `verify()`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesShouldRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If a module references a type in another module's internal package, structural verification can report an API access violation. This test helps catch cases where a developer accidentally imports `DefaultPricingPolicy` instead of `PricingPolicy`.

In addition to architectural checks, a Spring context test can confirm that the bean is created and the contract is injected properly:

```java
package com.acme.shop;

import com.acme.shop.pricing.PricingPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class PricingBeanIntegrationTests {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void pricingPolicyShouldBeAvailableAsBean() {
        assertThat(applicationContext.getBean(PricingPolicy.class))
                .isNotNull();
    }
}
```

This context test example requires the project's corresponding testing imports and dependencies, such as Spring Boot Test and AssertJ. It verifies bean instantiation at runtime; `ApplicationModules.verify()` checks architectural dependency rules. The two types of tests answer different questions and can coexist in the test suite.

## 8. Common Organizational Mistakes

| Practice | Problem | Solution |
|---|---|---|
| Placing implementations in the module's root package | The implementation easily becomes an unintended part of the default API | Move the implementation into an internal package. |
| Consuming module injects a concrete implementation class | Creates a direct dependency on implementation details | Inject the public interface or contract. |
| Assuming the `internal` package stops Spring from creating beans | Beans may not be registered if component scanning is misunderstood | Place the application class in the root package or configure scanning appropriately. |
| Assuming the `public` modifier means module API | Java visibility does not replace module rules | Rely on the root package and named interfaces to design the API. |
| Letting internal types appear in API signatures | Callers still have to know an internal detail | Use public data types in parameters and return values. |
| Registering multiple implementations of the same contract without explicit selection | Spring may fail to disambiguate which bean to inject | Use a single appropriate implementation or configure `@Primary` / `@Qualifier`. |

## 9. Practical Guidelines

When a module needs to provide a Spring bean to other modules, define the contract first, place the contract in the module's API package, and place the implementation class and collaborators in the internal package. Let Spring register the bean with `@Component` or `@Bean`; consuming modules inject only the contract. Finally, run Spring Modulith structural verification to protect boundaries as the code evolves.

If a module needs to expose a group of types in a separate sub-package, consider declaring that package as a named interface per the Spring Modulith model. Publishing a package should be an intentional design decision; avoid opening an entire internal package merely to resolve a dependency injection error.

## References

- [Spring Modulith – Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework – Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html)
