# Organizing Packages by Layer or by Feature with Internal Layering

In a layered architecture, defining each part's responsibilities is only half the job. We also need to choose how to arrange classes and interfaces across packages so readers can locate related code, change a feature with minimal impact on other parts, and preserve the intended dependency directions.

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module—learning to organize software using layered architecture. In the **Layer Boundaries and Rules** chapter, we focus on two common package layouts: grouping code by technical layer, or grouping by feature and then dividing layers inside each feature. Neither approach is always right for every project; the choice should reflect system scale, team workflow, and the boundaries to protect.

## What Is Package by Layer?

In a layer-first organization, top-level packages typically represent kinds of technical responsibility. For example, a shop application can be structured as follows:

```text
com.example.shop
├── controller
│   ├── OrderController.java
│   └── ProductController.java
├── application
│   ├── OrderService.java
│   └── ProductService.java
├── domain
│   ├── Order.java
│   ├── Product.java
│   └── PricingPolicy.java
├── repository
│   ├── OrderRepository.java
│   └── ProductRepository.java
└── persistence
    ├── JpaOrderRepository.java
    └── JpaProductRepository.java
```

Looking at the package names, readers recognize that `controller` holds HTTP communication components, `application` orchestrates use cases, `domain` holds models and problem rules, and `persistence` contains storage implementations. This approach is easy to grasp when the application is small, the number of features is modest, and components in the same layer are often changed or reviewed together.

However, as the number of features grows, each package can turn into a long list mixing code from many business areas. To trace the order creation flow, a reader has to jump through `controller`, `application`, `domain`, `repository`, and `persistence`, distinguishing which classes belong to orders and which belong to products. The classes of a single feature end up scattered by technical category.

## What Is Package by Feature?

In a feature-first organization, top-level packages represent business areas or system capabilities. Components serving the same feature sit near each other:

```text
com.example.shop
├── orders
│   ├── OrderController.java
│   ├── PlaceOrderService.java
│   ├── Order.java
│   └── OrderRepository.java
├── catalog
│   ├── ProductController.java
│   ├── ProductQueryService.java
│   ├── Product.java
│   └── ProductRepository.java
└── customers
    ├── CustomerController.java
    ├── CustomerService.java
    ├── Customer.java
    └── CustomerRepository.java
```

When modifying the order placement flow, most relevant code can be found inside `orders`. This layout highlights functional areas and can cut down on jumping across multiple technical packages.

Yet grouping by feature does not mean ignoring layer boundaries. If `OrderController`, `Order`, and JPA code all sit together in one large package, responsibilities can still get mixed. As a feature grows, the `orders` package itself can accumulate too many classes, making it hard to distinguish presentation, orchestration, business logic, and persistence.

## Combining Them: By Feature, Layered Internally

A frequently useful hybrid puts features at the outer package level and separates responsibilities inside each feature. For example:

```text
com.example.shop
├── orders
│   ├── api
│   │   ├── OrderController.java
│   │   ├── CreateOrderRequest.java
│   │   └── OrderResponse.java
│   ├── application
│   │   ├── PlaceOrderService.java
│   │   └── PlaceOrderCommand.java
│   ├── domain
│   │   ├── Order.java
│   │   ├── OrderLine.java
│   │   ├── PricingPolicy.java
│   │   └── OrderRepository.java
│   └── infrastructure
│       ├── JpaOrderRepositoryAdapter.java
│       ├── OrderJpaEntity.java
│       └── SpringDataOrderJpaRepository.java
├── catalog
│   ├── api
│   ├── application
│   ├── domain
│   └── infrastructure
└── customers
    ├── api
    ├── application
    ├── domain
    └── infrastructure
```

Here, `orders` is the feature boundary; `api`, `application`, `domain`, and `infrastructure` represent internal responsibilities. An order placement flow can be traced within one area while technical details still have clear homes.

It is not mandatory for every feature to contain all four subpackages. A simple read-only feature may not need a separate `domain` package yet; a small feature might only have `api` and `application`. Create packages only when they help express a boundary or group code meaningfully, avoiding empty directories just to make diagrams look symmetrical.

## Dependency Direction Matters More Than Package Names

Package names do not automatically guarantee sound architecture. What must be preserved are the dependency rules among responsibilities. In a typical organization:

```mermaid
flowchart TD
    A[API / Controller] --> B[Application]
    B --> C[Domain rules]
    B --> D[Repository port]
    E[Persistence adapter] -. implements .-> D
    E --> F[(Database)]
```

The controller receives protocol data and calls a use case. Application orchestrates the work and uses required abstractions. Domain holds problem rules. The infrastructure adapter performs persistence according to the contract needed by application or domain. When using dependency injection, Spring can wire implementations to interfaces at application startup.

For example, the order-saving interface can be declared on the inside:

```java
package com.example.shop.orders.domain;

public interface OrderRepository {
    void save(Order order);
}
```

The application service uses that contract:

```java
package com.example.shop.orders.application;

import com.example.shop.orders.domain.Order;
import com.example.shop.orders.domain.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderService {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void place(Order order) {
        order.confirm();
        orders.save(order);
    }
}
```

The adapter in the infrastructure package implements the interface with a concrete storage technology:

```java
package com.example.shop.orders.infrastructure;

import com.example.shop.orders.domain.Order;
import com.example.shop.orders.domain.OrderRepository;
import org.springframework.stereotype.Repository;

@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    JpaOrderRepositoryAdapter(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public void save(Order order) {
        jpa.save(OrderJpaEntity.from(order));
    }
}
```

`SpringDataOrderJpaRepository` and `OrderJpaEntity` represent the JPA details in the example. The main point is that business code uses the `OrderRepository` contract, while the implementation knows how to map and persist using JPA. Consequently, changing storage technology does not force order rules to depend on ORM APIs.

In Java, packages and modifiers also help control accessibility. Implementation classes or helpers can be kept package-private when they do not need to be exposed outside the package. Make `public` only those types that truly serve as cross-package touchpoints. This reduces the number of internal APIs that other parts might accidentally depend on.

## Comparing the Two Layouts

| Criterion | Package by Layer | Package by Feature, with Optional Internal Layering |
|---|---|---|
| Finding code for a feature | May require navigating multiple layer packages | Usually concentrated inside the feature package |
| Viewing technical responsibilities overall | Easy to see all controllers, services, or repositories of the same kind | Requires looking into each feature's sub-structure |
| Changes focused on one feature | May touch multiple technical packages | Usually more confined to one feature area |
| Reusing shared components | Easy to spot shared technical components, but prone to overly broad shared packages | Requires explicitly identifying what is truly shared across features |
| Risk as the project grows | Layer packages bloat and mix many business areas | Feature packages bloat or repeat structure if boundaries are unclear |

These are tendencies, not guarantees. A layer-first project can still be easy to navigate when features are few and naming conventions are strong. A feature-first project can still get tangled if packages lack clear boundaries or acquire arbitrary cross-dependencies.

## Choosing an Organization Based on Context

For small applications with few features and a team accustomed to working by technical layer, package-by-layer is often simple enough. When an application has multiple independent business areas and several teams modifying different features concurrently, package-by-feature keeps code and ownership closer to the work. When each feature contains substantial business rules and technical details, layering internally inside each feature preserves both views.

Helpful questions before deciding:

1. When modifying a feature, which packages does a developer usually need to open? Are the related classes close together?
2. Is it clear which components may call which components? Are there package cycles or calls reaching into another feature's internal details?
3. Which components are genuinely shared? Can stable contracts be placed in a shared location, or is code merely being dumped into `common`, `utils`, or `shared` because no one knows where it belongs?
4. Does the current structure support testing business rules independently and integration-testing adapters?

Avoid creating a `common` package containing everything. A component should be shared only when multiple callers use it and its semantics are stable. If two features share a concept name yet follow different rules, keeping them separate within each feature can be clearer than forcing them into a single shared class.

## Enforcing Package Boundaries Through Conventions and Checks

Packages are only a source-code organization mechanism; they do not by themselves stop a controller from calling `EntityManager` directly or a domain object from depending on `HttpServletRequest`. The development team needs to agree on dependency rules and verify them throughout development.

For example, rules like these can be established:

- `api` calls `application`, never persistence adapters directly.
- `application` orchestrates use cases and depends on needed abstractions.
- `domain` does not depend on controllers, HTTP, or JPA details.
- `infrastructure` may depend on inner contracts to supply implementations.
- One feature accesses only the public surface another feature allows; it does not read the other feature's internal classes directly.

These rules can be verified through code reviews, architecture tests with tools like ArchUnit, or build-system module boundaries when stronger isolation is needed. For example, an ArchUnit rule can verify that domain packages do not depend on `api` or `infrastructure` packages. A neat directory tree without dependency rules can still gradually turn into tightly coupled code.

In Spring Boot, placing the `@SpringBootApplication` class in a root package such as `com.example.shop` typically allows component scanning to cover the feature packages underneath. If the startup class is placed too deep, some controllers or adapters may fall outside the default scan scope; in that case, adjust package placement or configure scanning intentionally.

Finally, package organization does not dictate how many processes or servers the application runs on. Packages like `orders`, `catalog`, and `customers` can live together inside a single Spring Boot application. Splitting packages by feature expresses logical boundaries; splitting into build modules or deployed services is an additional decision made when independence, team scale, or operational needs genuinely warrant it.
