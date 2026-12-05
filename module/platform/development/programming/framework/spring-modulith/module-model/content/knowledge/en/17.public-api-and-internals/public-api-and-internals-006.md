# What Are the Risks of Returning Internal Types in a Public API?

A module might expose a service or interface in its API package while having a method return a type located in the `internal` package. The source code can still compile if that type has the `public` modifier, yet the public contract has leaked an implementation detail. Consuming modules may start using that internal type, weakening the boundary that Spring Modulith protects.

In Spring Modulith, Java's `public` modifier and a package's public API status are two different concepts. A module's root package is its default public API; subpackages are normally internal unless intentionally exposed, for example with `@NamedInterface`. Therefore, a `public` type in `orders.internal` is still an internal type according to the module model.

## 1. The Risk Starts in the Method Signature

Suppose the `orders` module exposes the `OrderLookup` interface, but its method returns `OrderView` located in the internal package:

```java
package com.acme.shop.orders;

import java.util.Optional;
import java.util.UUID;

import com.acme.shop.orders.internal.OrderView;

public interface OrderLookup {

    Optional<OrderView> findById(UUID orderId);
}
```

The `OrderView` type is declared `public` so it can appear in the signature:

```java
package com.acme.shop.orders.internal;

import java.util.UUID;

public record OrderView(
        UUID orderId,
        String status,
        String shippingAddress
) {}
```

The issue is not that Java permits such a declaration. The issue is that `orders`'s API now depends on a type in an internal implementation package and forces consumers to understand that type if they want to use the result. When another module imports or interacts with `OrderView`, it creates a dependency on an internal package of `orders`, violating the module boundary.

Simply changing `OrderView`'s modifier from `public` to package-private does not fix the design either. Doing so makes the internal type unusable from other modules, yet the public API still has an unsuitable signature and consumers cannot work with the result cleanly. You need to change the returned contract, not just the visibility modifier.

## 2. Other Places Where Internal Types Can Leak

Internal types can appear in many parts of a public contract, not only as a direct return type:

| Location in API | Leak example | Consequence |
|---|---|---|
| Return type | `OrderView findById(UUID id)` | Consumers must know the internal type to read the result |
| Generic type | `List<OrderEntity> findAll()` | The internal type still appears in the collection contract |
| Wrapper | `Optional<OrderView>` or `Page<OrderEntity>` | The wrapper does not hide the dependency on the element type |
| Input parameter | `void update(OrderInternalCommand command)` | Consumers must instantiate or reference the internal type |
| Checked exception | `throws InternalOrderException` | An internal error type becomes part of the exposed signature |
| Superclass or interface | Public API extends `InternalOrderOperations` | The public contract depends on an internal abstraction |

Nested types such as `Map<String, OrderEntity>`, `Optional<OrderView>`, or `List<OrderView>` can still expose internal types. Placing a type inside a generic, wrapper, or collection does not turn it into a public API.

Examine the entire signature of a public API: parameters, return types, generic types, exceptions, superclasses, implemented interfaces, and other public types consumers must reference. A seemingly small method can still create a very wide dependency contract.

## 3. Why Do Internal Type Leaks Cause Problems?

**Consumers become tied to implementation details.** Once a consumer uses `OrderView`, it can start relying on field names, record structure, or the current status representation. If `orders` changes how it reads data or replaces `OrderView` with another projection, consumers must change too.

**The module loses the freedom to refactor.** The `internal` package often holds entities, repository projections, persistence models, or objects tailored to a specific use case. When those types appear in the API, internal changes can become breaking contract changes for every consumer.

**Boundaries are crossed indirectly.** A consumer can start invoking methods, reading properties, or forwarding the internal type to a third module. The dependency no longer stops at the exposed API and spreads into the implementation package.

**Persistence details can escape.** If an API returns a JPA entity, consumers may end up depending on lazy associations, proxies, persistence context state, or table structure. That turns the storage layout into part of the business contract.

**Serialization and security risks increase.** Entities or internal views may contain fields not meant for consumers, bidirectional relationships, sensitive data, or structures unsuitable for serialization. A well-designed public DTO lets you control the exact data allowed across the boundary.

## 4. Distinguishing `public` in Java from Public in Spring Modulith

Consider the following types:

```text
com.acme.shop.orders
├── OrderLookup.java              <- default API package
└── internal
    ├── OrderView.java            <- internal package
    └── OrderRepository.java      <- internal package
```

`OrderView` may be declared `public` in Java so multiple classes in the application can reference it at the language level. However, the package `com.acme.shop.orders.internal` remains an internal package under the module convention.

Spring Modulith checks relationships between modules based on packages and source dependencies. If a consumer accesses an internal type, architecture verification can report a package access violation. `ApplicationModules.verify()` helps detect disallowed relationships in the module graph.

A well-designed public API only references types belonging to the module's own exposed packages or types from permitted dependencies. If a subpackage genuinely represents a contract that needs to be shared, expose it with a Named Interface and manage dependencies explicitly. Do not mark `internal` as a Named Interface merely to legitimize returning implementation types externally.

## 5. Redesigning with a DTO in the Public API

Instead of returning `OrderView` from an internal package, create a stable DTO in the `orders::api` Named Interface:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.orders.api;
```

The public DTO contains only the data consumers need:

```java
package com.acme.shop.orders.api;

import java.util.UUID;

public record OrderSummary(
        UUID orderId,
        String status,
        String shippingAddress
) {}
```

The public interface returns that DTO:

```java
package com.acme.shop.orders.api;

import java.util.Optional;
import java.util.UUID;

public interface OrderLookup {

    Optional<OrderSummary> findById(UUID orderId);
}
```

The implementation can use internal entities or projections, then convert them into the DTO before returning the result:

```java
package com.acme.shop.orders.internal;

import java.util.Optional;
import java.util.UUID;

import com.acme.shop.orders.api.OrderLookup;
import com.acme.shop.orders.api.OrderSummary;
import org.springframework.stereotype.Service;

@Service
class OrderLookupService implements OrderLookup {

    private final OrderRepository repository;

    OrderLookupService(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<OrderSummary> findById(UUID orderId) {
        return repository.findById(orderId)
                .map(order -> new OrderSummary(
                        order.getId(),
                        order.getStatus().name(),
                        order.getShippingAddress()
                ));
    }
}
```

The consumer depends only on the `orders::api` Named Interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::api"
)
package com.acme.shop.shipping;
```

```java
package com.acme.shop.shipping;

import java.util.UUID;

import com.acme.shop.orders.api.OrderLookup;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final OrderLookup orderLookup;

    public ShippingService(OrderLookup orderLookup) {
        this.orderLookup = orderLookup;
    }

    public void prepareShipment(UUID orderId) {
        orderLookup.findById(orderId).ifPresent(summary -> {
            // Use status and shippingAddress to prepare shipment.
        });
    }
}
```

The dependency graph shows `shipping` depending on the public contract of `orders`:

```mermaid
flowchart LR
    shipping[shipping] -->|orders::api| api
    subgraph ordersModule[orders module]
        api[Public API]
        implementation[Internal implementation]
        implementation -.implements.-> api
    end
```

`OrderLookupService` and `OrderRepository` can evolve inside `orders` without changing the types `shipping` uses. A public DTO also lets the owning module decide which fields are shared.

## 6. When Should You Use a Named Interface?

If a module has only a small API, the root package can suffice as the public API. Named Interfaces are useful when a module has multiple contract groups for different consumers, for example:

```text
com.acme.shop.orders
├── api
│   ├── OrderLookup.java
│   └── OrderSummary.java
├── events
│   └── OrderCompleted.java
└── internal
    ├── OrderEntity.java
    └── OrderRepository.java
```

You can expose each contract package under its own name:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.orders.api;
```

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

A consumer needing only the lookup API can declare `allowedDependencies = "orders::api"`; a consumer only receiving events can use `orders::events`. This helps control contract scope and keeps the `internal` package internal.

## 7. Verifying the Public API Does Not Leak Internal Types

Create an architecture test to verify module rules:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When a consumer references a type in an internal package of another module, `verify()` can detect the dependency or package access violation. Read the message to identify which consumer depends on the internal package, then trace back to the API signature that exposed that type.

Beyond architecture checks, review public APIs against a short checklist:

1. Do return types and all generic types belong to exposed packages?
2. Do parameter types, exceptions, and superinterfaces accidentally reference `internal`?
3. Does the DTO contain only the data consumers need?
4. Does the API unnecessarily expose entities, repository projections, or framework details?
5. Can consumers use the contract without importing internal packages?

`ApplicationModules.verify()` checks boundaries in the source code model. It does not evaluate whether a DTO exposes unnecessary business data or whether an API is stable from a product perspective. Those aspects still require review and contract-level testing.

## 8. Process for Resolving an Internal Type Found in an API

When you find an internal type in a public API, follow this sequence:

1. Identify where the internal type appears: return type, parameter, generic, exception, or supertype.
2. Find the consumers using that type and determine the exact data or behavior they need.
3. Design a public DTO or interface containing only the required contract.
4. Map the internal type to the DTO inside the owning module's implementation.
5. Update consumers to import only the API package or Named Interface.
6. Narrow `allowedDependencies` to the exact named interface the consumer uses.
7. Run `ApplicationModules.verify()` and contract tests to confirm both boundaries and behavior remain intact.

If an API is already used by multiple consumers, manage contract changes using appropriate versioning or a transition phase. Do not remove the old type before identifying all consumers that need to migrate.

## 9. Self-Check Exercise

For the `orders` module, evaluate the following signatures:

| API signature | Evaluation | Reason |
|---|---|---|
| `Optional<OrderSummary> findById(UUID id)` with `OrderSummary` in `orders::api` | Suitable | Return type belongs to an exposed API |
| `Optional<OrderView> findById(UUID id)` with `OrderView` in `orders.internal` | Leaks internal type | Consumers must know an internal type to use the result |
| `List<OrderEntity> findAll()` with `OrderEntity` as an internal JPA entity | High risk | Exposes persistence types and internal data structures |
| `void update(InternalOrderCommand command)` | Leaks via parameter | Consumers must construct an internal command type |
| `Optional<OrderSummary> findById(UUID id)` with implementation mapping entity to DTO | Suitable | Storage details remain inside the owning module |

Find a public method in your own example that returns a type from a subpackage. Determine whether that package is exposed or still internal, then redesign the signature to use only stable contracts. Finally, run `ApplicationModules.verify()` and verify that consumers no longer import internal types.
