# Testing Modules That Use Another Module's API

## Why test across public APIs?

In a modular monolith, one module can use another module's functionality through its exposed API. For example, the `orders` module needs to look up product information from the `catalog` module before calculating an order price.

A test for this relationship needs to answer two questions:

- Does the consuming module call the public API properly and handle the returned result correctly?
- When the two modules are bootstrapped together, can Spring create the required beans and does the integration flow work?

Spring Modulith provides `@ApplicationModuleTest` to bootstrap a module within a restricted scope. You can run the module standalone, run it with its directly dependent modules, or run it with the entire dependency tree. This enables testing module boundaries without starting every component of the application for each test.

## Example relationship between `catalog` and `orders`

Suppose the application has two modules:

- **catalog** owns product data and exposes a product lookup API.
- **orders** uses that API to calculate order prices.

Package structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── api
│   │   ├── ProductCatalog.java
│   │   ├── ProductDetails.java
│   │   └── package-info.java
│   └── internal
│       └── DefaultProductCatalog.java
└── orders
    ├── OrderPricing.java
    └── package-info.java
~~~

The `api` package is a named interface of `catalog`. The `orders` module is permitted to use contracts in that package, while how `catalog` stores and retrieves products remains in the `internal` package.

Named interface declaration:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.catalog.api;
~~~

Public API:

~~~java
package com.acme.shop.catalog.api;

import java.math.BigDecimal;

public interface ProductCatalog {
    ProductDetails findByCode(String code);
}
~~~

The return type is also part of the public API:

~~~java
package com.acme.shop.catalog.api;

import java.math.BigDecimal;

public record ProductDetails(
    String code,
    BigDecimal unitPrice
) {}
~~~

The `orders` module declares a dependency on the named interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

This declaration states that `orders` only needs `catalog`'s API. It does not need to import repositories, entities, or implementations inside `catalog.internal`.

## Consuming module using the API

A business class in `orders` injects `ProductCatalog`:

~~~java
package com.acme.shop.orders;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductDetails;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class OrderPricing {

    private final ProductCatalog products;

    public OrderPricing(ProductCatalog products) {
        this.products = products;
    }

    public PriceQuote quote(String productCode, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        ProductDetails product = products.findByCode(productCode);
        BigDecimal total = product.unitPrice()
            .multiply(BigDecimal.valueOf(quantity));

        return new PriceQuote(product.code(), quantity, total);
    }
}
~~~

Result type belonging to the `orders` module:

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;

public record PriceQuote(
    String productCode,
    int quantity,
    BigDecimal total
) {}
~~~

The real implementation of `ProductCatalog` may use internal repositories and entities. The `orders` module depends only on the exposed interface and `ProductDetails`.

## Bootstrapping tests with directly dependent modules

To test the flow where `orders` calls the real `catalog` implementation, place the test in the `orders` package and use `DIRECT_DEPENDENCIES`:

~~~java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderPricingIntegrationTests {

    @Autowired
    OrderPricing pricing;

    @Test
    void calculatesPriceUsingCatalogApi() {
        // Prepare product SKU-001 with unit price 20.00
        // using a fixture or catalog's test data setup mechanism.

        PriceQuote quote = pricing.quote("SKU-001", 2);

        assertThat(quote.total()).isEqualByComparingTo("40.00");
    }
}
~~~

The test resides in the `orders` package, so Spring Modulith identifies `orders` as the module under test. `DIRECT_DEPENDENCIES` requests bootstrapping `orders` together with the modules it directly depends on, which in this example includes `catalog`.

Spring Modulith restricts component scanning, auto-configuration, and entity scanning to the selected module scope. Consequently, the test can start real `catalog` beans to verify the integration contract while unrelated modules are left out of the context.

The example above assumes the test has prepared `SKU-001` data in `catalog`'s test data store. You can use a SQL fixture, test data builder, or a test-support API provided by the owning module. Data setup should respect `catalog`'s ownership.

## Choosing the right bootstrap mode

`@ApplicationModuleTest` supports three main modes:

| Mode | Context scope | When to use |
|---|---|---|
| STANDALONE | Only the module under test | Test module logic in isolation or replace external dependencies with mocks |
| DIRECT_DEPENDENCIES | Current module and directly dependent modules | Test integration with APIs of modules it calls directly |
| ALL_DEPENDENCIES | Current module and entire dependency tree, including transitive dependencies | Test when a flow requires modules across multiple dependency layers |

`STANDALONE` is the default. If the module under test injects a bean from another module while the context only bootstraps the current module, `ApplicationContext` creation can fail due to a missing bean.

When the goal is to verify real integration with another module's API, `DIRECT_DEPENDENCIES` is usually the right choice. Use `ALL_DEPENDENCIES` only when the flow genuinely requires transitive dependencies; expanding the context too broadly can slow down tests and obscure failure causes.

## Isolating a module by mocking external APIs

Not every `orders` test needs to run the real `catalog` implementation. When you want to test pricing rules in isolation, you can keep `STANDALONE` and replace `ProductCatalog` with a mock.

With Spring Framework supporting `@MockitoBean`:

~~~java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductDetails;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OrderPricingTests {

    @MockitoBean
    ProductCatalog products;

    @Autowired
    OrderPricing pricing;

    @Test
    void calculatesPriceFromCatalogResult() {
        given(products.findByCode("SKU-001"))
            .willReturn(new ProductDetails(
                "SKU-001",
                new BigDecimal("20.00")
            ));

        PriceQuote quote = pricing.quote("SKU-001", 2);

        assertThat(quote.total()).isEqualByComparingTo("40.00");
    }
}
~~~

In this test, Spring creates a mock for `ProductCatalog` and registers it in the `ApplicationContext`. The test verifies that `orders` consumes the API result correctly. The real `catalog` implementation is not started in this test.

A mock does not prove that `catalog` returns accurate data or that persistence queries work. Those behaviors must be tested inside the `catalog` module. When you need to confirm two modules collaborate for real, add a test using `DIRECT_DEPENDENCIES`.

For projects on older Spring Boot versions without `@MockitoBean`, you may need that version's corresponding bean mocking mechanism, such as `@MockBean`.

## Public APIs need testing on both sides

A cross-module API has at least two responsibilities to test:

**Provider module.** Tests in `catalog` verify that the API returns accurate data, handles missing products, and upholds `catalog`'s business rules.

**Consumer module.** Tests in `orders` verify that the module calls the right API, processes results, and reacts properly to errors or boundary values the API may return.

For instance, `catalog` should have dedicated tests for `ProductCatalog`. `orders` does not need to repeat all repository tests for `catalog`. Integration tests between the two modules only need to confirm critical business flows through the public contract.

This separation makes failures easier to localize. If `catalog` tests fail, the bug is in the provider module. If `orders` tests with mocks fail, the issue likely lies in how the consumer handles the contract. If a `DIRECT_DEPENDENCIES` test fails while both isolated suites pass, inspect bean configuration, wiring, or real interaction between the modules.

## Ensuring tests do not cross module boundaries

Tests should also respect public APIs. Do not import `catalog`'s internal implementations or repositories merely to prepare data for `orders`.

An import like this indicates a boundary violation:

~~~java
import com.acme.shop.catalog.internal.ProductRepository;
~~~

If `orders` needs test data from `catalog`, use fixtures or test support exposed by `catalog`, or set up data within tests belonging to `catalog`. Avoid opening internal packages just for test convenience.

`@ApplicationModuleTest` enables automatic module structure verification by default via `verifyAutomatically`. Additionally, you can maintain a separate architecture test:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test verifies structural rules and module dependencies. It complements integration tests rather than replacing business behavior verification.

## When to use real modules vs. mocks?

| Goal | Bootstrap approach | What is verified |
|---|---|---|
| Verify `orders` logic when the API returns specific data | STANDALONE + @MockitoBean | Consumer handles the contract properly |
| Verify `orders` collaborates with real `catalog` | DIRECT_DEPENDENCIES | Wiring and integration flow through the API |
| Verify a dependency flow across multiple modules | ALL_DEPENDENCIES | Integration behavior across the dependency tree |
| Verify `catalog` implementation | Tests placed in `catalog` | Provider's API and business rules |

If a module needs too many beans from other modules just to start, that may signal tight coupling. Consider narrowing the API, moving responsibilities to the proper owning module, or switching interactions to domain events if the consumer only needs to react when something happens.

Do not choose `ALL_DEPENDENCIES` as the default fix for every context startup failure. First identify which dependencies are contracts under test, which can be mocked, and which suggest the module design should be revisited.

## Practice exercise

The `billing` module uses the public API of the `customers` module to fetch customer details and generate invoices. The `customers` module has a named interface `customers::api`.

Design the tests for `billing`:

1. A `STANDALONE` test mocking the customer API to verify how `billing` creates an invoice.
2. A `DIRECT_DEPENDENCIES` test using the real `customers` implementation to verify the integration flow.
3. A test in `customers` to verify the API returns accurate information and handles non-existent customers.
4. An architecture verification test ensuring `billing` only depends on `customers::api`.

Expected outcome: `billing` tests reside in the `billing` package and import only public types from `customers`. The mocked test confirms `billing`'s isolated behavior; the `DIRECT_DEPENDENCIES` test confirms wiring and real integration. `customers` tests verify the API implementation where it is owned.

## Completion criteria

You have mastered this topic when you can place tests in the proper module package, pick `STANDALONE` or `DIRECT_DEPENDENCIES` based on the goal, use `@MockitoBean` to isolate external APIs, test integration flows through public APIs, and keep tests within module boundaries.

References:

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [ApplicationModuleTest.BootstrapMode API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.BootstrapMode.html)
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
