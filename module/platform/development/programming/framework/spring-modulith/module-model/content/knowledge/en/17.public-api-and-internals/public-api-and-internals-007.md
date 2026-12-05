# How Do Generic Types Leak Internals?

This lesson belongs to the **API and Internals** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps define business boundaries, public APIs, and dependencies between packages in a Spring Boot application. A module may keep implementation classes, entities, and adapters in an internal package, yet inadvertently expose those types in API signatures through generic types.

For example, `List` is a public Java type, but `List<OrderEntity>` still exposes the `OrderEntity` type. A generic wrapper does not automatically hide its element type. If a public API returns, accepts, or inherits from a generic type whose type argument resides in an internal package, consuming modules may be forced to know about that internal detail.

## 1. Generic Types Can Carry Dependencies to Internal Types

Suppose the `order` module is organized as follows:

~~~text
com.acme.shop.order
├── OrderQuery.java
├── OrderSummary.java
└── internal
    ├── OrderEntity.java
    ├── OrderMapper.java
    └── persistence
        └── JpaOrderRepository.java
~~~

The `order` module wants to keep `OrderEntity` and the repository inside the `internal` package. However, the following API returns a list of internal entities:

~~~java
package com.acme.shop.order;

import java.util.List;
import com.acme.shop.order.internal.OrderEntity;

public interface OrderQuery {

    List<OrderEntity> findAll();
}
~~~

At first glance, the return type looks like `List`, a familiar and public type. Yet the actual contract is `List<OrderEntity>`. Consumers need to know the element type if they want to read data, invoke methods, or declare variables with a concrete type.

A generic argument is part of the type signature. Therefore, wrapping an internal type in `List`, `Optional`, `Map`, or another wrapper does not eliminate the dependency.

## 2. Why Are Generic Arguments Still Visible?

Java uses type erasure when compiling generics. For example, the JVM descriptor of a method returning `List<OrderEntity>` uses the raw type `List`. However, generic signature information is still stored in the class file so the compiler and analysis tools can understand the type parameters.

We can distinguish two layers of information:

- **Runtime representation:** generics are usually erased at the JVM descriptor level; both a `List<OrderEntity>` and a `List<OrderSummary>` are represented as `List`.
- **Compile-time contract:** the generic signature still describes the element as `OrderEntity` or `OrderSummary`, enabling the compiler to check types and architecture analysis tools to extract type relationships.

Therefore, type erasure is not a way to hide dependencies in API design. Spring Modulith relies on ArchUnit's dependency model to analyze type references in compiled code; generic signatures can expose the types used as type arguments.

## 3. Generic Return Types Exposing Internals

A public method may return a generic type containing an internal type:

~~~java
package com.acme.shop.order;

import java.util.Optional;
import com.acme.shop.order.internal.OrderEntity;

public interface OrderQuery {

    Optional<OrderEntity> findById(String orderId);
}
~~~

Here, `Optional` is not the problem. The leaked type is `OrderEntity`, located in the `order.internal` package.

A consumer that wants to process the result may end up referencing the internal type directly:

~~~java
package com.acme.shop.shipping.internal;

import com.acme.shop.order.OrderQuery;
import com.acme.shop.order.internal.OrderEntity;

class ShippingPlanner {

    void prepare(OrderQuery orders, String orderId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();
        // Read status and shipping details from the internal entity.
    }
}
~~~

When that happens, the `shipping` module acquires a dependency on the internal package of `order`. Under the encapsulation convention, consumers should use types belonging to the default API or a named interface exposed by the `order` module.

Even if the consumer does not declare a variable of type `OrderEntity`, invoking specific methods on the element can cause the consumer's code to reference that internal type. Thus, evaluate both the API signature and how consumers actually use the result.

## 4. Generic Parameter Types Can Also Expose Internals

The inbound direction of an API carries the same risk:

~~~java
package com.acme.shop.order;

import java.util.List;
import com.acme.shop.order.internal.OrderCommand;

public interface OrderImport {

    void importOrders(List<OrderCommand> commands);
}
~~~

A consumer wishing to call `importOrders` must build a list containing `OrderCommand`. If the command type lives in an internal package, the consumer must depend on the part the module intended to keep private.

The same situation arises with:

~~~java
public interface OrderBatchProcessor {

    void process(Map<String, OrderCommand> commands);

    void validate(Collection<OrderCommand> commands);
}
~~~

Container types such as `Map` and `Collection` do not conceal `OrderCommand`. The generic argument remains part of the input contract.

If consumers need to send data into the `order` module, define a stable command DTO in the public API, or expose a dedicated named interface for the input contract.

## 5. Nested Generics Still Expose Deeply Nested Types

A generic signature can be nested across multiple levels:

~~~java
public interface OrderReport {

    Map<String, List<Optional<OrderEntity>>> findGroupedOrders();
}
~~~

The internal type `OrderEntity` still appears at the deepest level. Swapping wrappers or adding more generic levels does not remove that reference.

Some common forms:

| Signature | Leaked internal type |
|---|---|
| `List<OrderEntity>` | `OrderEntity` |
| `Optional<OrderEntity>` | `OrderEntity` |
| `Map<String, OrderEntity>` | `OrderEntity` |
| `Page<OrderEntity>` | `OrderEntity` |
| `CompletableFuture<OrderEntity>` | `OrderEntity` |
| `ResponseEntity<List<OrderEntity>>` | `OrderEntity` |
| `Map<String, List<OrderEntity>>` | `OrderEntity` |

What needs to be inspected is the entire generic type tree, not just the outer type. When reviewing an API, trace type arguments all the way down to the concrete types inside.

## 6. Wildcards and Type Variables Do Not Hide Internals

Wildcards can make signatures more flexible, but they do not erase the referenced type:

~~~java
public interface OrderQuery {

    List<? extends OrderEntity> findAll();

    void archive(List<? super OrderEntity> orders);
}
~~~

Both `? extends OrderEntity` and `? super OrderEntity` still mention `OrderEntity`. Consumers still have to know that type to work with the contract in a type-safe manner.

Type variables with internal bounds can also expose implementation types:

~~~java
public interface InternalOrderQuery<T extends OrderEntity> {

    List<T> findAll();
}
~~~

Even though the method uses the name `T`, the bound `T extends OrderEntity` still ties the generic contract to an internal type. Renaming the type parameter to `T`, `R`, or `E` does not make the dependency disappear.

## 7. Generic Superclasses and Interfaces Can Also Leak Internals

The risk is not limited to return types or parameters. An API type may extend a generic superclass or implement a generic interface with an internal type argument:

~~~java
package com.acme.shop.order;

import com.acme.shop.order.internal.OrderEntity;

public class OrderPage extends Page<OrderEntity> {
}
~~~

Or:

~~~java
package com.acme.shop.order;

import com.acme.shop.order.internal.OrderEntity;

public interface OrderStream extends Publisher<OrderEntity> {
}
~~~

In both cases, the public type still carries a generic relationship to `OrderEntity`. Consumers using `OrderPage` or `OrderStream` can be pulled into knowing about the internal type.

When designing a public class, record, or interface, inspect its generic superclass, implemented interfaces, and type parameter bounds—not just the methods declared directly.

## 8. Distinguishing Internal Implementation Dependencies from Public API Leaks

Not every generic reference to an internal type is an API bug. The scope and location of the declaration determine its meaning.

| Case | Meaning |
|---|---|
| An internal implementation class has a `List<OrderEntity>` field. | Internal dependency within the module; usually appropriate if that class legitimately processes entities. |
| A private method in an adapter takes `Optional<OrderEntity>`. | Implementation detail; does not automatically become a contract for external consumers. |
| An interface in the API package returns `List<OrderEntity>`. | Public API leaking an internal type in a generic signature. |
| A consuming module declares or directly manipulates `OrderEntity`. | Cross-module dependency on an `internal` package; may violate encapsulation. |
| A public API uses `List<OrderSummary>` belonging to the API package. | Clear public contract without forcing consumers to know internal entities. |

A private field in an implementation still creates a class dependency in the type analysis model. However, it does not mean that type has been exposed to other modules. Distinguish a provider's internal dependencies from type leaks through the API surface.

## 9. Redesigning with a DTO or Public Contract

A common approach is to keep entities and persistence models inside the module while returning DTOs or view types belonging to the public API.

For example, define the result type in the root package of `order`:

~~~java
package com.acme.shop.order;

public record OrderSummary(
    String orderId,
    String status,
    String deliveryAddress
) {
}
~~~

The public API uses only this type:

~~~java
package com.acme.shop.order;

import java.util.List;
import java.util.Optional;

public interface OrderQuery {

    List<OrderSummary> findAll();

    Optional<OrderSummary> findById(String orderId);
}
~~~

The internal implementation can map entities into DTOs:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderSummary;

class OrderMapper {

    OrderSummary toSummary(OrderEntity entity) {
        return new OrderSummary(
            entity.id(),
            entity.status(),
            entity.deliveryAddress()
        );
    }
}
~~~

Consumers only need to know `OrderSummary`:

~~~java
package com.acme.shop.shipping.internal;

import com.acme.shop.order.OrderQuery;
import com.acme.shop.order.OrderSummary;

class ShippingPlanner {

    void prepare(OrderQuery orders, String orderId) {
        OrderSummary order = orders.findById(orderId).orElseThrow();
        // Plan shipment using public data.
    }
}
~~~

Thus, the `order` module retains the freedom to change its entities, ORM mappings, and repositories. The `shipping` module depends on a more stable public contract.

## 10. Using a Named Interface When the Contract Resides in a Subpackage

If a query API needs to be grouped separately from the default API, you can place the public types in a subpackage and annotate it with `@NamedInterface`.

Example:

~~~java
@org.springframework.modulith.NamedInterface("query")
package com.acme.shop.order.query;
~~~

The types in the named interface:

~~~java
package com.acme.shop.order.query;

public record OrderSummary(String orderId, String status) {
}
~~~

~~~java
package com.acme.shop.order.query;

import java.util.List;
import java.util.Optional;

public interface OrderQuery {

    List<OrderSummary> findAll();

    Optional<OrderSummary> findById(String orderId);
}
~~~

The `shipping` module declares the permitted dependency:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"order::query"}
)
package com.acme.shop.shipping;
~~~

A named interface helps expose the exact contract group. It does not make an internal type safe merely because that type is placed inside a generic on the interface. API type arguments must still belong to the exposed surface and have stable semantics.

## 11. Do Not Use Raw Types or Object to Hide Type Leaks

One seemingly simple workaround is to drop the generic argument:

~~~java
public interface OrderQuery {

    List findAll();
}
~~~

Or return `List<Object>`:

~~~java
public interface OrderQuery {

    List<Object> findAll();
}
~~~

This approach loses type information, forces consumers to cast, and can introduce runtime errors. It neither improves contract quality nor clarifies data ownership.

Similarly, using `Object`, `Map<String, Object>`, or unstructured JSON strings just to avoid referencing an internal type shifts the problem from a static dependency to a weak, hard-to-govern contract.

Create a public DTO, projection, or interface that accurately represents the data consumers need. If the data genuinely needs flexibility, design a structured schema with clear compatibility rules.

## 12. Verifying Type Leaks with Spring Modulith

After defining the API and internal packages, run the architecture check:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Suppose `order` exposes the root package or the `query` named interface, yet `shipping` references `com.acme.shop.order.internal.OrderEntity`. Spring Modulith can detect that the consumer is accessing an internal package of the `order` module.

When verification fails, trace:

1. Which type is the consuming module referencing?
2. In which generic argument, bound, superclass, or method signature does that type appear?
3. Does the package containing that type belong to the default API, a named interface, or internal?
4. Does the consumer genuinely need that entity/implementation type?
5. Can it be replaced with an appropriate DTO or public contract?

Do not open the entire module just to make verification pass. If the type genuinely needs to be shared, move it intentionally into a public contract and evaluate whether it is stable and semantically sound.

## 13. Generic API Review Checklist

Before exposing an interface or class, review:

- [ ] Does the return type contain generic arguments belonging to an internal package?
- [ ] Does any parameter type contain an internal type inside a collection or wrapper?
- [ ] Are there multi-level nested generic types?
- [ ] Do `extends` or `super` wildcards reference internal types?
- [ ] Do type variables have internal classes or interfaces as bounds?
- [ ] Do public superclasses or implemented interfaces have internal generic arguments?
- [ ] Do shared types belong to the API package or a named interface?
- [ ] Does the DTO contain only the data consumers need without leaking entities/ORM models?
- [ ] Can consumers use the API without importing internal packages?
- [ ] Does `ApplicationModules.verify()` pass with the declared module rules?

This checklist helps catch type leaks before an API is adopted by many modules. Once a contract is widely used, changing a generic argument can become a breaking compatibility change affecting many consumers.

## Takeaways

Generic types do not conceal internal types. `List<InternalType>`, `Optional<InternalType>`, `Page<InternalType>`, nested generics, wildcards, and type variable bounds can all carry references to internal types in a signature. Runtime type erasure does not remove the generic contract stored in class file metadata and inspected by the compiler or analysis tools.

Keep entities, repositories, and implementation models in internal packages; expose stable DTOs or interfaces in the root package or a named interface. Review the entire generic type tree of fields and API signatures, and use `ApplicationModules.verify()` to detect unintended consumer dependencies on internal packages.
