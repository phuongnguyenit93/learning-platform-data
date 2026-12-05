# Generic Types Determine Which Entity Type Is Processed

## 1. Generics Are Part of the Callback Contract

In the **Lifecycle and Callbacks** chapter of the **SPRING_DATA_COMMONS** module, a callback's generic type parameter indicates which kind of domain object the callback handles. For example:

```java
final class CustomerNameCallback implements BeforeConvertCallback<Customer> {
    // ...
}
```

`Customer` here is the entity type, not the ID type and not the repository name. When the infrastructure resolves this generic information, it can filter callbacks for compatible domain objects. The `EntityCallback<T>` API describes domain type binding by assignability. [EntityCallback API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallback.html)

In this lesson, the primary examples use **synchronous Spring Data JDBC** callbacks to provide a concrete signature. Commons provides the shared abstraction; each module supplies callbacks at the lifecycle points it supports.

After this lesson, you will be able to:

- Read generic declarations to determine a callback's entity scope.
- Choose between a concrete domain type, a shared interface, and a broad scope such as `Object`.
- Explain why generic types in source code must be resolvable by infrastructure at runtime.
- Verify callback selection via the dispatcher rather than only calling callback methods directly.
- Distinguish entity-type filtering from bean registration, execution order, and store capabilities.

## 2. Multiple Conditions Determine Whether a Callback Actually Runs

Declaring `<Customer>` does not itself create a persistence invocation point. For a callback to be used in an application, it must satisfy all relevant conditions:

| Condition | Question to Answer |
| --- | --- |
| Right callback type | Does the current path invoke `BeforeConvertCallback`, `BeforeSaveCallback`, or another type? |
| Right module | Does the imported interface belong to JDBC, R2DBC, MongoDB, or another module? |
| Registered | Is the callback instance inside the context or dispatcher used by this path? |
| Compatible domain type | Does the resolved generic accept the current entity? |
| Right execution model | Is this the synchronous or reactive API? |
| Supported operation path | Does the running operation pass through the module's callback checkpoint? |

The selection process can be visualized by the following diagram. This is an explanatory model of the conditions, not a guarantee of internal optimization order in every implementation.

```mermaid
flowchart TD
    A[Module operation reaches a checkpoint] --> B[Select the matching callback interface]
    B --> C[Resolve supported entity type]
    C --> D{Is the entity compatible?}
    D -->|Yes| E[Include callback in execution chain]
    D -->|No| F[Skip this callback]
    E --> G[Run according to configured order]
    G --> H[Pass resulting entity to the next step]
```

For example, a `BeforeConvertCallback<Customer>` bean does not become a before-delete callback just because the deleted object is also a Customer. The generic answers **which object to handle**; the callback interface answers **which checkpoint type to participate in**.

## 3. Type Scope Is Selected by Compatibility

Suppose the domain model has the following relationships:

```text
HasDisplayName
├── Customer
└── Supplier

Product
```

`Customer` and `Supplier` implement `HasDisplayName`; `Product` does not implement this interface.

| Callback Generic | Customer | Supplier | Product |
| --- | --- | --- | --- |
| `BeforeConvertCallback<Customer>` | Matches | Does not match | Does not match |
| `BeforeConvertCallback<Supplier>` | Does not match | Matches | Does not match |
| `BeforeConvertCallback<HasDisplayName>` | Matches | Matches | Does not match |
| `BeforeConvertCallback<Object>` | Matches | Matches | Matches |

This table assumes the callbacks have properly resolved types and are registered in the same path and checkpoint. Matching in the table does not prove an actual database operation will invoke that checkpoint.

### 3.1. A Shared Interface Is a Domain Decision

An interface like `HasDisplayName` can represent a shared capability the callback truly needs: reading the display name for validation. The callback does not need to know every specific property of Customer or Supplier.

Do not attach an interface only to accidentally pull an entity into rules that do not belong to it. Adding `implements HasDisplayName` to a new root can also expand the scope of shared callbacks. Changing type relationships should be treated as changing related persistence behavior.

### 3.2. Supertypes Can Cover Subtypes

If a domain class has subclasses, a callback for the supertype can be compatible with instances of a subclass. Do not design under the assumption that the filter only checks `entity.getClass() == DeclaredType.class`.

This also increases the responsibility of code returning results: a callback for a supertype must not reconstruct a supertype instance and drop subclass-specific state. For immutable data, preserve the contract of the actual domain type being persisted.

### 3.3. This Is Not Java Generic Variance Assignment

The fact that the dispatcher passes a Customer to a `HasDisplayName` callback does not mean a `BeforeConvertCallback<Customer>` variable can be arbitrarily assigned to `BeforeConvertCallback<HasDisplayName>`. One is callback selection by compatible entity; the other is Java's type rules for generic interfaces.

## 4. Domain Example for Spring Data JDBC

The public types below are placed in corresponding Java files in the same package `example.callbacks`. The example uses records, so Java 17 or newer is required in the sample project.

Shared domain interface:

```java
package example.callbacks;

public interface HasDisplayName {
    String displayName();
}
```

Customer aggregate:

```java
package example.callbacks;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("customer")
public record Customer(@Id Long id, String displayName)
        implements HasDisplayName {
}
```

Supplier aggregate:

```java
package example.callbacks;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("supplier")
public record Supplier(@Id Long id, String displayName)
        implements HasDisplayName {
}
```

Product aggregate:

```java
package example.callbacks;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("product")
public record Product(@Id Long id, String sku) {
}
```

The example's assumed rules are:

- Customer has leading and trailing whitespace stripped from its name before conversion to write data.
- Every aggregate implementing HasDisplayName must have a non-blank display name.
- Product uses SKU and does not participate in this display-name rule.

Mapping annotations indicate the storage context; callback scope is still declared via generics, not inferred from table names.

## 5. Callback for a Single Entity

```java
package example.callbacks;

import org.springframework.core.annotation.Order;
import org.springframework.data.relational.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(50)
public final class CustomerNameCallback
        implements BeforeConvertCallback<Customer> {

    @Override
    public Customer onBeforeConvert(Customer aggregate) {
        String name = aggregate.displayName();
        if (name == null) {
            return aggregate;
        }
        return new Customer(aggregate.id(), name.strip());
    }
}
```

Importing `org.springframework.data.relational.core.mapping.event.BeforeConvertCallback` is the key part of the example. In JDBC, the method receives the aggregate root and returns the same or adjusted instance before conversion into database changes. [JDBC BeforeConvertCallback API](https://docs.spring.io/spring-data/jdbc/docs/current/api/org/springframework/data/relational/core/mapping/event/BeforeConvertCallback.html)

Immutable objects are not mutated in place. The callback returns a new Customer while preserving the old Customer's ID. The service layer should also use the return value from the persistence operation per the repository contract, rather than assuming the input instance was updated.

A concrete generic keeps the implementation free of `if (aggregate instanceof Customer)` branches. The code can focus on Customer rules, while type selection is the dispatcher's responsibility when type information is properly provided.

In this example, null is preserved so a subsequent validation callback produces a meaningful error. This is a choice for the illustrative processing chain, not a mandatory rule for every domain.

## 6. Callback for a Group of Entities via an Interface

```java
package example.callbacks;

import org.springframework.core.annotation.Order;
import org.springframework.data.relational.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(100)
public final class RequiredDisplayNameCallback
        implements BeforeConvertCallback<HasDisplayName> {

    @Override
    public HasDisplayName onBeforeConvert(HasDisplayName aggregate) {
        String name = aggregate.displayName();
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Display name is required");
        }
        return aggregate;
    }
}
```

This callback accepts both Customer and Supplier under the defined model. It returns the exact object received, so it does not lose the concrete aggregate type.

For a Customer named `"  Lan  "`, the expected flow is:

```text
Customer("  Lan  ")
    → CustomerNameCallback
Customer("Lan")
    → RequiredDisplayNameCallback
Customer("Lan")
    → JDBC conversion and persistence step
```

For Supplier, only the shared callback matches out of the two callbacks above. For Product, neither callback matches by domain type.

### 6.1. Ordering and Generics Solve Two Different Problems

`@Order(50)` and `@Order(100)` make the intended order among matching callbacks explicit. Lower order values have higher priority; callbacks with the same order should not be used to express a mandatory dependency. [Spring Ordered API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/Ordered.html)

Generics do not automatically make a Customer callback run before a shared interface callback. Do not rely on an intuition that "more specific types always take precedence". If rules require an order, configure the order explicitly.

When a callback returns a new instance, subsequent steps must receive that resulting instance. Do not design a callback that switches to an unrelated domain type expecting the dispatcher to rebuild an entirely different chain for the new type.

## 7. Why Type Erasure Does Not Mean All Generic Information Disappears

Java uses type erasure: type parameters are replaced by bounds or Object in the corresponding bytecode elements, and the compiler may insert casts or bridge methods. There is no distinct runtime class for each syntax `GenericCallback<Customer>` or `GenericCallback<Supplier>`. [Oracle: Type Erasure](https://docs.oracle.com/javase/tutorial/java/generics/erasure.html)

However, declaring a concrete class can provide a generic type signature for the framework to inspect. Distinguish:

```java
final class CustomerNameCallback
        implements BeforeConvertCallback<Customer> {
    // ...
}
```

from a class that only keeps an unbound type variable:

```java
class GenericCallback<T> implements BeforeConvertCallback<T> {

    @Override
    public T onBeforeConvert(T entity) {
        return entity;
    }
}
```

The expression `new GenericCallback<Customer>()` does not automatically create a runtime class named GenericCallbackOfCustomer. Do not assume a variable declared with `<Customer>` is enough for every registration mechanism to resolve the domain type from an instance.

### 7.1. Closing Type Variables in a Concrete Subclass

You can keep a generic base class for structural reuse, then close the type in a subclass:

```java
package example.callbacks;

import org.springframework.data.relational.core.mapping.event.BeforeConvertCallback;

abstract class TypedBeforeConvert<T> implements BeforeConvertCallback<T> {
}

final class SupplierBeforeConvert extends TypedBeforeConvert<Supplier> {

    @Override
    public Supplier onBeforeConvert(Supplier entity) {
        return entity;
    }
}
```

Here the inheritance chain explicitly expresses `T = Supplier`. When also using proxies, factories, or wrappers, verify the metadata actually seen by the registration path rather than only looking at the local variable where the object was created.

### 7.2. Using ResolvableType to Inspect Declarations

A diagnostic snippet for a concrete class:

```java
import org.springframework.core.ResolvableType;
import org.springframework.data.mapping.callback.EntityCallback;

Class<?> domainType = ResolvableType.forClass(CustomerNameCallback.class)
        .as(EntityCallback.class)
        .resolveGeneric(0);

System.out.println(domainType == Customer.class); // true
```

`ResolvableType` allows traversing supertypes, interfaces, and generic parameters. The snippet above demonstrates reading declared metadata; it does not replace an application dispatcher test after beans are registered and actual wrappers applied. [Spring ResolvableType API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ResolvableType.html)

If resolution does not yield the expected concrete domain type, check where an unclosed type variable, raw type, or intermediate class dropped the required information.

## 8. Lambdas, Raw Types, and Object

### 8.1. Lambdas Are Typed at Compile Time but Have Limited Runtime Metadata

A lambda is valid syntax because BeforeConvertCallback is a functional interface:

```java
BeforeConvertCallback<Customer> callback =
        customer -> new Customer(customer.id(), customer.displayName().strip());
```

However, Commons documentation notes that callbacks implemented as lambdas do not expose type information for filtering the way classes or enums do; having to evaluate a callback against incompatible entities can hurt throughput. When explicit domain-type filtering is needed, use a concrete implementation class. [Commons: Registering Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html#entity-callbacks.registering)

Do not work around this by relying on ClassCastException as a business condition. A callback that was legitimately selected and executed can still throw due to a bug; swallowing all ClassCastExceptions hides that bug.

### 8.2. Raw Types Lose the Type Contract

```java
// Missing concrete generic domain type.
class RawCallback implements BeforeConvertCallback {

    @Override
    public Object onBeforeConvert(Object entity) {
        return entity;
    }
}
```

This declaration does not state "only handle Customer". If the body casts entity to Customer, readers must manually verify an assumption that the type contract no longer expresses.

Do not use raw types to make the compiler ignore entity-type mismatches. Pick the right generic parameter and keep type checking at the declaration site.

### 8.3. Object Is an Intentionally Broad Scope

`BeforeConvertCallback<Object>` differs from a raw type in how the contract is written, yet still covers every Object-compatible instance at the corresponding checkpoint. It fits when the rule is genuinely universal and the body handles that entire scope.

If an implementation contains a long list of branches for Customer, Supplier, Product, consider splitting into per-domain callbacks or using a meaningful shared abstraction. Narrow scope ensures changing one entity type rarely drags in unrelated behavior.

## 9. Registering Callbacks and Preserving Type Information

In the primary example, the two callbacks had `@Component`. The application must scan the right package and use JDBC infrastructure that has access to those beans.

Another registration approach is declaring a bean that returns an instance of the concrete class:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CallbackConfiguration {

    @Bean
    CustomerNameCallback customerNameCallback() {
        return new CustomerNameCallback();
    }
}
```

When choosing this `@Bean` approach for the example, remove the corresponding component registration to avoid creating two beans with the same function. Do not include both configurations and assume the callback only runs once.

A bean name such as `customerCallback` is not a domain-type filter. A method returning `CustomerNameCallback` still needs a proper generic declaration; conversely, a generically named bean can still be filtered accurately if type metadata and registration path match.

When constructing a dispatcher manually, the `EntityCallbacks` API also allows adding callbacks by instance; registration methods use generic resolution to determine supported types. [EntityCallbacks API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/EntityCallbacks.html)

## 10. Testing Selection Through the Dispatcher

Calling `callback.onBeforeConvert(customer)` directly only tests the method body. It does not prove the infrastructure will skip that callback when encountering Product.

The JUnit Jupiter example below uses the domain types from earlier. Stateful probes are strictly for test observation; singleton business callbacks must be designed for concurrent operations.

```java
package example.callbacks;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;

import org.junit.jupiter.api.Test;
import org.springframework.core.annotation.Order;
import org.springframework.data.mapping.callback.EntityCallbacks;
import org.springframework.data.relational.core.mapping.event.BeforeConvertCallback;

class CallbackTypeSelectionTest {

    @Order(100)
    static final class CustomerProbe implements BeforeConvertCallback<Customer> {

        int calls;
        Customer lastSeen;

        @Override
        public Customer onBeforeConvert(Customer entity) {
            calls++;
            lastSeen = entity;
            return entity;
        }
    }

    static final class NamedProbe implements BeforeConvertCallback<HasDisplayName> {

        int calls;

        @Override
        public HasDisplayName onBeforeConvert(HasDisplayName entity) {
            calls++;
            return entity;
        }
    }

    @Test
    void selectsCallbacksByAssignableDomainType() {
        CustomerProbe customerProbe = new CustomerProbe();
        NamedProbe namedProbe = new NamedProbe();
        EntityCallbacks callbacks = EntityCallbacks.create(
                customerProbe, namedProbe);

        Customer customer = new Customer(1L, "Lan");
        Supplier supplier = new Supplier(2L, "Acme");
        Product product = new Product(3L, "SKU-003");

        assertSame(customer,
                callbacks.callback(BeforeConvertCallback.class, customer));
        assertSame(supplier,
                callbacks.callback(BeforeConvertCallback.class, supplier));
        assertSame(product,
                callbacks.callback(BeforeConvertCallback.class, product));

        assertEquals(1, customerProbe.calls);
        assertEquals(2, namedProbe.calls);
    }

    @Test
    void passesTheReturnedInstanceToTheNextCallback() {
        CustomerProbe probe = new CustomerProbe();
        EntityCallbacks callbacks = EntityCallbacks.create(
                probe, new CustomerNameCallback());
        Customer original = new Customer(1L, "  Lan  ");

        Customer result = callbacks.callback(
                BeforeConvertCallback.class, original);

        assertNotSame(original, result);
        assertEquals("  Lan  ", original.displayName());
        assertEquals("Lan", result.displayName());
        assertEquals(original.id(), result.id());
        assertSame(result, probe.lastSeen);
        assertEquals(1, probe.calls);
    }
}
```

The first test covers both positive and skipped cases: CustomerProbe is only called for Customer, NamedProbe is called for Customer and Supplier, while Product passes through unaltered by the probes.

The second test registers the probe before the normalization callback in the input list, yet uses order to express execution sequence. It verifies the new instance actually reaches the later callback while preserving the ID.

The test examples in this lesson are illustrative code. In a real project, add integration tests to confirm the context, module, repository, and storage operations in use actually pass through this checkpoint. A manually constructed dispatcher does not test component scanning or application template configuration.

## 11. Same Callback Name, Different Module and Execution Model

Do not pick an import based solely on the short name `BeforeConvertCallback`.

| Context | What to Check |
| --- | --- |
| Spring Data JDBC in example | Relational interface receives aggregate and returns entity directly. |
| Spring Data R2DBC | Before-convert callback also receives table info and returns Publisher per reactive API. |
| A document store | Signature may include collection or store-specific data structures. |
| Module with its own mapping from underlying library | Inspect the actual lifecycle API; do not assume all Commons callbacks apply. |

The R2DBC example describes the callback `onBeforeConvert(T entity, SqlIdentifier table)`, tied to conversion into OutboundRow. Do not copy JDBC's single-parameter method verbatim into an R2DBC callback. [R2DBC: EntityCallbacks](https://docs.spring.io/spring-data/relational/reference/r2dbc/entity-callbacks.html)

Generics still express the domain type, while the callback signature and execution timing are determined by the module. The `ReactiveEntityCallbacks` API returns Mono and invocation of matching callbacks occurs upon subscription. [ReactiveEntityCallbacks API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/callback/ReactiveEntityCallbacks.html)

A synchronous callback does not automatically become reactive because the entity type is the same. Commons documentation separates the two callback families by execution API. [Commons: Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)

## 12. Generics Do Not Define Database Operation Scope

### 12.1. Aggregate Roots and Nested Components

In Spring Data JDBC, lifecycle callbacks apply to the aggregate root. If Customer contains multiple Addresses, declaring an `<Address>` callback does not automatically guarantee it runs for each Address when saving Customer. When internal components need processing, place logic in the enclosing aggregate's callback or a module-supported mechanism. [JDBC: Lifecycle Events](https://docs.spring.io/spring-data/relational/reference/jdbc/events.html)

These are two separate conditions: the Address type may be declared properly, yet the current save path never submits Address to the dispatcher as an independent root.

### 12.2. ID Types, Collections, and Projections

| Misconception | Accurate Determination |
| --- | --- |
| Repository uses UUID ID so callback needs `<UUID>` | The callback generic is the entity type, e.g., Customer; ID is a different concept. |
| Calling `saveAll` so callback needs `<List<Customer>>` | Look at the entity unit received by the checkpoint; do not infer from container types at the call API. |
| Query returns DTO so entity callback surely receives DTO | Projection/materialization has its own processing path; must check the module. |
| Callback `<Customer>` belongs exclusively to CustomerRepository | Callbacks are not scoped by repository name via that generic. |
| Two tables both have display_name so shared callback accepts both | Type relationships and registration govern selection, not matching column names. |

### 12.3. Custom Queries and Direct Write Paths

Repository fragments, bulk updates, handwritten SQL, or driver APIs can take paths different from the standard aggregate save flow. Do not treat having a `<Customer>` bean as proof that every statement modifying the Customer table executes the rule in the callback.

When a rule is a mandatory invariant, explicitly identify where it is enforced across all allowed write paths. A callback can be part of the implementation, yet coverage must be verified across actual operations.

## 13. Connecting with Auditing and Shared Callbacks

Module auditing may use the callback infrastructure itself. If you write additional callbacks for the same entity or shared interface, verify the interaction among steps: which callback normalizes first, which validates data, and which populates metadata.

Concrete generics help narrow scope, yet do not resolve conflicts when two callbacks modify the same property. Ordering rules and each callback's responsibility must be clearly expressed.

For example, a Customer name normalization callback must not accidentally reset ID, version, or auditing info when constructing an immutable copy. Values outside its modification responsibility must be preserved in the constructor or copy method.

When an existing entity newly implements a shared interface, check auditing or validation callbacks targeting that interface as well. A small change in a class declaration can cause an entity to participate in more persistence steps than before.

## 14. Diagnosing Out-of-Scope Callback Execution

| Symptom | Points to Check |
| --- | --- |
| Callback does not run for Customer | Are import, bean registration, checkpoint, and sync/reactive API all right? |
| Runs for more types than expected | Is generic Object, an overly broad supertype, or a raw type? |
| Lambda is hard to filter by entity type | Switch to a concrete class with an explicit generic and test via dispatcher. |
| Generic base class fails to resolve concrete type | Has the type variable been closed on the implementing class? |
| ClassCastException when encountering another entity | Is there a raw type, manual cast, or wrapper breaking the contract? |
| Shared callback skips new entity | Does the entity truly implement the shared interface and pass through the checkpoint? |
| Immutable data modified but next step gets old value | Is the resulting instance returned and used in the chain? |
| Same-purpose callback runs twice | Were two beans created from component scanning and manual configuration? |
| Direct call test passes but app does not run callback | Add tests for discovery and actual repository/template flows. |
| Child entity callback does not run when saving root | Check the module's aggregate root scope. |

The readable choice is declaring callbacks with a concrete domain-type class, or a narrow domain interface when a rule is genuinely shared. Then verify both selection and the integration path. In Spring Data Commons, generics tell the infrastructure which entity type a callback targets; the module, registration, and checkpoint determine whether that callback participates in the running operation.