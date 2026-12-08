# Entity: Continuous Identity Across Changes

In Domain-Driven Design (DDD), an **Entity** is a domain object identified by its own identity and maintaining that identity throughout its lifecycle, even though its attributes may change. A customer remains the same customer when changing their name or address; an order remains the same order when adding line items, changing the delivery address, or transitioning from draft to confirmed.

The key point of an Entity does not lie in how many attributes it has or which table it is stored in. What makes it an Entity is that the business needs to track that exact object over time. Therefore, the model needs a stable identifier, behavior suited to its lifecycle, and rules protecting the object's state.

## 1. Why Do We Need Entities?

In a business domain, many objects continue to exist even as the information describing them changes. If the system treats an object merely as a collection of attributes, it may mistake a changed object for a completely new one.

For example, a customer has the following information:

```text
Customer
- customerId: C-1042
- name: Nguyen An
- email: an@example.com
- phone: 090...
- address: Ho Chi Minh City
```

Later, the customer changes their email and address. The system still needs to recognize this as customer `C-1042`, preserving their order history, credit limit, support conversations, and previous business relationships. If email were used as the identity, changing the email could cause the system to treat this person as a new customer or break old links.

Entities solve that continuous tracking need with a stable identifier. Descriptive attributes may change; the identity remains intact.

## 2. Identity Differs from Attributes

Identity answers the question: "Which object is this?". Attributes answer the question: "What characteristics does this object currently have?". Two Entities can have identical attributes and still be two different objects.

For example, two customers with the same name, same address, and same phone number are not necessarily the same person. Conversely, a customer who changes their name after updating official documents is still the same Entity if the business determines their identity has not changed.

| Criterion | Identity | Attribute |
| --- | --- | --- |
| Answers | Which object? | What characteristics does the object have? |
| Changes over time | Usually stable over the lifecycle | May change according to business rules |
| Used for | Identifying and referencing the same object | Describing, computing, and applying rules |
| Examples | `CustomerId`, `OrderId` | Name, email, address, status |

Some attributes may be very important, even used for searching or matching, yet that does not make them an identity. Email, phone number, company name, or address can change, be reused, or not be unique in all situations. Only use an attribute as a business identifier when domain experts confirm it is stable, unique, and has clear management rules.

## 3. An Entity's Identifier Needs to Be Stable Within the Business Scope

An identifier is a value used to recognize a specific Entity. It is often represented by a dedicated type such as `CustomerId`, `OrderId`, or `InvoiceId` instead of using a generic string everywhere.

A good identifier should:

- Distinguish the object to be identified within the defined scope.
- Not change merely because the name, address, status, or descriptive data changes.
- Have clear rules for generation, storage, and passing across components.
- Have a data type that expresses the right meaning to avoid accidentally passing IDs between different Entity types.

For example, `OrderId` and `CustomerId` might both be represented by a UUID, yet they should not be treated as interchangeable. Dedicated types help the compiler catch certain identifier-mismatch errors.

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "OrderId is required");
    }
}

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "CustomerId is required");
    }
}
```

An identifier can be a natural business code if it is genuinely stable and unique, or an opaque code generated specifically for it. You should not assume a database primary key is automatically the business identity. A database key is a storage detail; an Entity identifier belongs to the domain model and needs to be chosen according to business rules.

Identity also has scope. `CustomerId` in the CRM bounded context is not automatically the same concept as `CustomerId` in the Billing context. The two contexts may need mapping or an agreed-upon linking identifier. You should not infer that two Entities are the same merely because they share the same field name or UUID format.

## 4. How Does an Entity Differ from a Value Object?

An Entity is identified by its identity. A Value Object is identified by the values of the attributes that compose it. Two Value Objects with the same values in the same context are generally considered equivalent; two Entities with identical attributes can still be two different objects.

| Criterion | Entity | Value Object |
| --- | --- | --- |
| Means of identification | Stable identifier | Attribute values |
| Comparison | Same identity | Same constituent values |
| Mutability | Can change through lifecycle behavior | Usually immutable; changes by creating a new value |
| Lifecycle | Can be tracked independently | Usually exists as part of an Entity or Aggregate |
| Examples | `Customer`, `Order`, `Invoice` | `Money`, `Address`, `DateRange` |

For example, two addresses with the same house number, street, city, and postal code can be considered the same `Address` value. Yet two customers living at the same address are still two different Entities. When a customer's address changes, we typically replace the old `Address` Value Object with a new value inside the `Customer` Entity.

You should not choose between Entity and Value Object solely based on whether the object has an ID in the database. Ask whether the business needs to track its identity and lifecycle or only cares about the current value.

## 5. Entities Have Both Data and Behavior

An Entity should not just be a bag of data with getters and setters for every field. It should expose behaviors that express what the business allows to be performed, while protecting the rules related to its state.

For example, an order may allow changing the shipping address while it is still a draft, but reject changes after it has been confirmed:

```java
public final class Order {
    private final OrderId id;
    private ShippingAddress shippingAddress;
    private OrderStatus status;

    public Order(OrderId id, ShippingAddress shippingAddress) {
        this.id = Objects.requireNonNull(id);
        this.shippingAddress = Objects.requireNonNull(shippingAddress);
        this.status = OrderStatus.DRAFT;
    }

    public void changeShippingAddress(ShippingAddress newAddress) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Shipping address can only change while the order is a draft"
            );
        }
        this.shippingAddress = Objects.requireNonNull(newAddress);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (other == null || getClass() != other.getClass()) return false;
        Order order = (Order) other;
        return id.equals(order.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

This is a simplified example; the types `ShippingAddress`, `OrderStatus`, and `OrderId` need to be defined separately. `id` is immutable after creation; the address and status change through business methods. Comparing two `Order` objects is based on `OrderId`, not on the current address or status.

In a real system, order confirmation rules typically also check line items, quotes, payment, and inventory reservation. Those conditions need to be placed in the models and workflows that own them. The example only illustrates how an Entity controls behavior and protects its own state.

## 6. Comparing Entities by Identity

Two objects in memory may be two distinct instances yet represent the same stored Entity. If both share the same identifier within the same Entity type and the same bounded context, they are generally considered the same domain object.

```java
Order first = orderRepository.findById(orderId).orElseThrow();
Order second = orderRepository.findById(orderId).orElseThrow();

// first and second may be two different instances,
// yet represent the same Order by OrderId.
boolean sameOrder = first.equals(second);
```

Conversely, two orders with the same customer, address, and item list are still two different Entities if their `OrderId` values differ.

When implementing `equals()` and `hashCode()` in Java, pay attention to the following:

- Only use the stable identifier to compare Entities; do not include mutable attributes in `equals()` or `hashCode()`.
- The two methods must be consistent: if two Entities are equal, their hash codes must be equal.
- If the Entity is `final`, use `getClass()` to ensure only objects of the exact same type are compared. In systems with inheritance or ORM proxies, choose an appropriate strategy consistent with the framework.
- Do not allow the identifier to change after the Entity has been used as a key in a `HashSet` or `HashMap`.

A safe approach is to generate the domain ID as soon as the Entity is instantiated, rather than waiting for the database to assign an ID on the first save. If you must use a persistence-assigned ID, design equality for unsaved objects carefully; two Entities without IDs must not be considered equal merely because both have `null`.

## 7. How Do Entities and Aggregates Relate?

An Entity can exist standalone or as a member inside an Aggregate. An **Aggregate** is the consistency boundary of a group of domain objects; the Aggregate Root is the Entity allowed to be accessed from the outside to coordinate changes and protect the invariants of the entire cluster.

For example, `Order` can be the Aggregate Root and `OrderLine` an internal Entity:

```mermaid
classDiagram
    class Order {
        OrderId id
        OrderStatus status
        confirm()
        addLine()
        removeLine()
    }
    class OrderLine {
        OrderLineId id
        Sku sku
        Quantity quantity
        changeQuantity()
    }
    Order "1" *-- "1..*" OrderLine
```

`OrderLine` may have its own identifier because the business needs to track individual lines, for example when changing quantity or handling a rejected line. However, code outside the Aggregate should operate through `Order`, rather than loading and modifying `OrderLine` independently if doing so could break order rules.

Not every Entity is an Aggregate Root. If an object only has meaning within the lifecycle of a parent object and their invariants need to be protected together, it usually fits as an internal member of an Aggregate. Conversely, if it needs its own lifecycle, access boundary, and consistency boundary, a separate Aggregate may be needed.

## 8. Referencing Entities Inside and Outside an Aggregate

Within an Aggregate, you can hold direct references to child Entities because they belong to the same consistency boundary. Across Aggregates, it is generally best to reference by identifier instead of holding the entire object graph.

For example, `Order` can store `CustomerId` instead of holding a `Customer` object that can change independently. When customer information is needed, an application service or a policy can fetch the data through an appropriate contract.

Across bounded contexts, this principle is even more important. The Order context should not hold and directly mutate a `Customer` Entity owned by CRM. It can store `CustomerId` according to an agreed contract or maintain a local copy of data needed for its own purposes. Each context retains control over its own internal model and lifecycle.

## 9. An Entity Is Not Synonymous with a Database Record

A row in a table can be used to store an Entity, yet not every data row is an Entity in the domain model. Some data is merely configuration, lookup records, or reporting data. Conversely, an Entity can be stored across multiple tables or reconstructed from multiple data sources.

| Perspective | Key Question |
| --- | --- |
| Entity in the domain model | Which object needs identity and behavior across its lifecycle? |
| Database record | How is the data organized and stored? |
| DTO / API model | What data needs to be transferred across communication boundaries? |
| Read model | What data needs to be optimized for querying and display? |

An ORM may call a table-mapped class an `Entity`, yet that is persistence terminology. In DDD, the more important question is whether that class reflects a domain concept with identity, behavior, and rules. You should not turn every table into a behavior-rich Entity merely to fit a technical convention.

## 10. When Should You Use an Entity?

A concept is usually suitable as an Entity when it exhibits one or more of the following signs:

- The business needs to recognize the same object across multiple changes.
- The object has its own lifecycle, including creation, updates, state transitions, or termination.
- Objects with identical attributes still need to be distinguished from one another.
- Other objects need to reference it using a stable identifier.
- There are rules or behaviors that need to be executed on the object itself.

Common examples include `Customer`, `Order`, `Invoice`, `Shipment`, `Subscription`, or `Employee`, depending on the business domain.

A concept may not need to be an Entity if it is identified solely by its value and has no independent lifecycle. For example, the shipping address on an order can be a `ShippingAddress` Value Object. An address record does not necessarily need an independent identifier if the business only cares about its content.

## 11. Common Mistakes When Designing Entities

**Using a mutable attribute as identity.** Email, name, or phone number can change or be reused. Define the identifier according to domain rules.

**Equating an Entity with a data table.** This approach produces classes devoid of domain behavior and couples the model to the storage structure.

**Putting all data into one giant Entity.** A `Customer` class can get stuffed with sales, billing, credit, support, and shipping information even though each area has its own rules. Consider bounded contexts and Aggregates to define boundaries.

**Allowing every attribute to be modified via public setters.** External components can bypass rules and create invalid states. Expose behaviors expressed in the business language.

**Comparing Entities by all attributes.** When a single attribute changes, two instances of the same object may be treated as different. Entity equality needs to be based on identity.

**Using an unstable ID in `hashCode()`.** When an ID changes after an object is added to a `HashSet`, lookups or removals may stop working properly. Establish the ID strategy right from Entity creation.

**Sharing Entities across bounded contexts.** Two contexts may have different perspectives on the same real-world object. Communicate via identifiers and contracts, or use mapping when needed.

## 12. Process for Identifying and Modeling Entities

You can use the following steps when exploring a business concept:

1. **Identify the object:** ask whether the business needs to track this object over time.
2. **Find the identity:** determine what distinguishes it from other objects and whether the identifier is stable.
3. **Separate attributes:** clearly note which data describes the object and which data truly defines its identity.
4. **Define the lifecycle:** identify states, actions, and events for creation, updates, and termination.
5. **Place behavior in the model:** choose methods that reflect business actions and protect invariants.
6. **Define the Aggregate:** determine whether the Entity is a root or belongs to another Aggregate; clarify the consistency boundary.
7. **Define references:** decide where to use object references and where to store only identifiers.
8. **Choose persistence:** map the Entity to the database without letting persistence details dictate domain meaning.
9. **Test identity:** verify same ID, different ID, attribute changes, and the object's lifecycle.

## 13. Testing Identity and Lifecycle

Entity tests need to verify both identity and behavior:

| Scenario | Expected Result |
| --- | --- |
| Two instances with the same `OrderId` | Considered the same Entity under the chosen equality rules |
| Two orders with different `OrderId` values but identical attributes | Treated as two different Entities |
| Changing shipping address of a draft order | Identity remains unchanged; address is updated |
| Changing shipping address of a confirmed order | Rejected if domain rules do not allow it |
| Changing order status | `OrderId` remains unchanged |
| Creating two Entities without an ID | Must not be assumed equal merely because both lack an ID |

Beyond unit tests, you need to test loading Entities from a repository: an ID must always map to the right object within the context scope, and an update operation must not accidentally create a new record when the goal is to modify an existing Entity.

## 14. Principles to Remember

An Entity is an object with continuous identity across changes. The identifier tells us which object it is; attributes describe its current condition; behavior controls how the object is changed according to business rules.

Distinguish Entities from Value Objects and database records, choose a stable identifier within the right bounded context, protect the lifecycle with behaviors instead of arbitrary setters, and clearly determine which Aggregate the Entity belongs to. When the model preserves identity across changes, the system can reliably maintain history, relationships, and business rules.
