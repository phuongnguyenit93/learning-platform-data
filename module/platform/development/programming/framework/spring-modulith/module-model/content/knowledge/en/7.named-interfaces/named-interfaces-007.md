# SPI Package and API Package in the Same Module

An Application Module can expose an API for other modules to call while also providing an SPI so other modules can supply implementations. Both kinds of contracts can coexist in the same module because they serve two different extension directions:

- **API package** contains the contracts a module provides for consumers to use.
- **SPI package** contains extension contracts defined by the owning module that other modules can implement.

In Spring Modulith, the default API package is the module's root package. An SPI is typically placed in a subpackage and exposed with **@NamedInterface**. This lesson uses an **orders** module example to show how to organize both contracts, how consuming modules declare dependencies, and how Spring injects an implementation into the SPI-owning module.

## 1. API and SPI solve two different needs

Suppose an e-commerce application has an **orders** module. This module needs to expose ordering functionality for **checkout** to use. At the same time, **orders** wants to let the **promotions** module supply a pricing adjustment policy.

The two contracts play different roles:

| Contract | Who defines it? | Who uses it? | Who implements it? |
|---|---|---|---|
| API **OrderManagement** | **orders** module | **checkout** module | **orders** module |
| SPI **OrderPricingPolicy** | **orders** module | **orders** module | **promotions** module |

An API answers the question: "What functionality does this module provide to consumers?"

An SPI answers the question: "What behavior does this module allow an external component to supply or replace?"

The SPI remains a contract owned by the **orders** module. The **promotions** module implements that contract, but it does not own its definition.

## 2. Organizing an API package and an SPI package in the same module

A package structure can look like this:

~~~text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── spi
│   │   ├── package-info.java
│   │   └── OrderPricingPolicy.java
│   └── internal
│       └── DefaultOrderManagement.java
├── checkout
│   └── CheckoutFacade.java
└── promotions
    └── PromotionalPricingPolicy.java
~~~

In this example:

- **com.acme.shop.orders** is the base package of the **orders** Application Module. Public types here belong to the default API package (the unnamed interface).
- **com.acme.shop.orders.spi** is a subpackage of the same **orders** module. When declared as a Named Interface, types in this package become part of an exposed API named **spi**.
- **com.acme.shop.orders.internal** contains internal implementations.
- **checkout** and **promotions** are modules consuming different contracts of **orders**.

**spi** is not a separate Application Module. It is a Named Interface residing inside the **orders** module. Exposing an SPI does not alter the module's business ownership.

## 3. Declaring the API in the root package

The **orders** module exposes ordering functionality through an interface in its base package:

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;

public interface OrderManagement {

    String placeOrder(String customerId, BigDecimal subtotal);
}
~~~

This is the API that other modules can use. By default rules, Spring Modulith treats the module's root package as the unnamed interface. Therefore, you do not need to add **@NamedInterface** to the root package.

The **checkout** module uses the API:

~~~java
package com.acme.shop.checkout;

import com.acme.shop.orders.OrderManagement;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class CheckoutFacade {

    private final OrderManagement orderManagement;

    CheckoutFacade(OrderManagement orderManagement) {
        this.orderManagement = orderManagement;
    }

    String confirmCheckout(String customerId, BigDecimal subtotal) {
        return orderManagement.placeOrder(customerId, subtotal);
    }
}
~~~

**checkout** only needs to know the **OrderManagement** contract. This module does not need to know the implementation classes, repositories, or internal data structures of **orders**.

## 4. Declaring the SPI in a Named Interface

The **orders** module defines an extension point so another module can provide a pricing policy:

~~~java
package com.acme.shop.orders.spi;

import java.math.BigDecimal;

public interface OrderPricingPolicy {

    BigDecimal apply(String customerId, BigDecimal subtotal);
}
~~~

To expose the **com.acme.shop.orders.spi** package, add the annotation in **package-info.java**:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

After this declaration, **OrderPricingPolicy** is a type belonging to the **spi** Named Interface. Other modules can reference this type if the consumer's dependency rules permit it.

The **@NamedInterface("spi")** annotation only marks the package as a named exposed interface. It does not discover implementations, register Spring beans, or activate Java **ServiceLoader**. Bean creation and selection remain handled by Spring or by the extension mechanism designed by the application.

## 5. The owning module uses its own SPI

The internal implementation of **orders** can inject **OrderPricingPolicy** to execute the use case:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderManagement;
import com.acme.shop.orders.spi.OrderPricingPolicy;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderManagement implements OrderManagement {

    private final OrderPricingPolicy pricingPolicy;

    DefaultOrderManagement(OrderPricingPolicy pricingPolicy) {
        this.pricingPolicy = pricingPolicy;
    }

    @Override
    public String placeOrder(String customerId, BigDecimal subtotal) {
        BigDecimal finalPrice = pricingPolicy.apply(customerId, subtotal);
        // Persist the order with finalPrice in the real implementation.
        return "order-" + customerId;
    }
}
~~~

Here, **DefaultOrderManagement** belongs to the **orders** module and references an SPI that also belongs to the **orders** module. This is an internal relationship within the same module. **orders** does not need to import the **PromotionalPricingPolicy** class or know which module provides the implementation.

## 6. Another module implements the SPI

The **promotions** module provides an implementation for **OrderPricingPolicy**:

~~~java
package com.acme.shop.promotions;

import com.acme.shop.orders.spi.OrderPricingPolicy;
import java.math.BigDecimal;
import org.springframework.stereotype.Component;

@Component
class PromotionalPricingPolicy implements OrderPricingPolicy {

    @Override
    public BigDecimal apply(String customerId, BigDecimal subtotal) {
        return subtotal.multiply(new BigDecimal("0.90"));
    }
}
~~~

This class belongs to the **promotions** module, yet it implements an interface owned by **orders**. Because the **promotions** source code imports **OrderPricingPolicy**, the dependency graph has an edge from **promotions** to the **orders :: spi** Named Interface.

When the application starts, Spring needs to detect the **PromotionalPricingPolicy** bean during component scanning and inject it into **DefaultOrderManagement**. If no matching bean exists, the application cannot instantiate the service that requires the SPI. If multiple implementations exist, you must design a clear selection strategy, such as using **@Primary**, **@Qualifier**, **@Order**, or injecting a list of providers and applying selection rules.

The crucial point is that the source-code dependency direction still flows from the module implementing the SPI to the module defining the SPI. The fact that Spring injects the implementation at runtime does not mean **orders** has a source-code dependency on the **promotions** module.

## 7. Declaring separate allowedDependencies for each consumer

**checkout** uses the default API package of **orders**, so it declares this in **checkout**'s root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.checkout;
~~~

**promotions** implements a type belonging to the **spi** Named Interface, so it declares:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.promotions;
~~~

The two consuming modules have different dependency permissions:

| Consuming module | Contract needed | Declaration |
|---|---|---|
| **checkout** | Default API package | **"orders"** |
| **promotions** | Named Interface **spi** | **"orders :: spi"** |

If a consumer needs both the default API and the SPI, it can declare both:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "orders", "orders :: spi" }
)
package com.acme.shop.someconsumer;
~~~

**allowedDependencies** is declared on the consuming module because it describes the outgoing dependencies that the module is permitted to have. This declaration does not turn **orders**'s internal packages into an API.

## 8. Dependency graph and runtime injection flow

With the example above, the source-level dependency graph can be represented as follows:

~~~text
checkout ───────────────> orders (API package)

promotions ─────────────> orders :: spi

orders.internal ────────> orders.spi
       (same module)
~~~

When the application runs, Spring creates the beans and wires them together:

~~~text
CheckoutFacade
      |
      v
OrderManagement
      |
      v
DefaultOrderManagement
      |
      v
OrderPricingPolicy <──── PromotionalPricingPolicy
~~~

The first diagram describes type dependencies between modules. The second diagram describes bean wiring at runtime. The two views are related but not identical: an implementation bean can be injected into the SPI-owning module without creating an import from the owning module to the implementing module.

## 9. When should you use an API package vs. an SPI package?

| Need | Appropriate structure |
|---|---|
| Another module calls stable business functionality | Default API package |
| Another module supplies an implementation for an extension point | Named Interface **spi** |
| Multiple modules need to listen to domain events | Named Interface **events** |
| Types serving only the module's internal implementation | Internal subpackage such as **internal** |
| A consumer needs both functionality and extension points | Allow both the API package and the corresponding Named Interface |

Not every module needs an SPI. If a module does not need to accept external implementations, do not create an **spi** package just to make the structure look uniform. An exposed SPI is a contract the module must maintain; only create one when there is a real extension point.

## 10. Common design mistakes

**Putting the SPI in the root package alongside the API without distinguishing purpose.** When APIs called by consumers and SPIs meant for providers are mixed together, readers struggle to tell who calls and who implements each contract. You can separate the SPI into a subpackage with its own Named Interface.

**Assuming the name `spi` automatically exposes the package.** Package names are merely conventions. You must declare **@NamedInterface("spi")** to expose the subpackage.

**Granting a consumer access to the entire module when it only needs the SPI.** If **promotions** only implements **OrderPricingPolicy**, restrict it with **orders :: spi**. This keeps the consumer's dependency surface clear.

**Letting the SPI-owning module import a concrete implementation.** When **orders** imports **PromotionalPricingPolicy**, the dependency direction is inverted and the core domain module becomes coupled to the provider. Have **orders** depend on its own interface and let Spring inject the implementation.

**Confusing a Named Interface with a plugin loader.** **@NamedInterface** exposes an architectural contract. It does not register providers or pick implementations automatically. Configure Spring beans and selection strategies separately.

**Exposing an SPI with no consumer or provider.** An interface with no real extension need increases the API surface and maintenance cost. Start from a concrete use case and only create an SPI when there is a clear reason.

## 11. Verifying module boundaries

You can check dependency rules with an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This verification helps detect:

1. **checkout** accessing internal types of **orders** instead of the exposed API package.
2. **promotions** accessing the **orders.spi** package when the Named Interface or matching dependency rule has not been declared.
3. A consumer creating dependencies outside its **allowedDependencies** list.
4. Dependency cycles between Application Modules.

Architecture tests check module boundaries, whereas whether Spring can instantiate the provider bean must be confirmed with an appropriate context test or integration test. The two kinds of tests protect different concerns: architectural dependency permissions and runtime implementation wiring.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): default API package, Named Interfaces, and Application Modules.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): checking dependency rules and module boundaries.
- [Spring Modulith Javadoc — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html): declaring a Named Interface for a package.
