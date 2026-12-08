# Entities and Value Objects

In a domain model, a business concept can be represented as an **entity** or a **value object**. Both help describe the data and rules of a domain, but they answer two different questions:

- With an entity, what matters is **which object** is being referred to and how it persists over time.
- With a value object, what matters is **what value** is being represented; two objects with the same value are considered equivalent.

These are two foundational concepts in Domain-Driven Design (DDD). Distinguishing them properly helps the model express business rules clearly, define how objects are compared, control state changes, and choose an appropriate persistence strategy.

## 1. What is an Entity?

An **entity** is an object in the domain that has its own identity and is tracked throughout its lifecycle. An entity's state can change, but those changes do not turn it into a different entity.

Examples in a sales system:

- A customer is identified by a customer ID. Their name, address, or phone number may change, yet they remain the same customer.
- An order has its own order ID. Its status can transition from `Draft` to `Confirmed`, then `Shipped` or `Cancelled`; it is still the same order.
- A bank account retains its identity across many deposits, withdrawals, and balance changes.

### 1.1. Entity Identity

Identity is the most important characteristic of an entity. In software, identity is typically represented by a stable identifier such as `CustomerId`, `OrderId`, or a UUID.

Example:

```java
public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}

public final class Customer {
    private final CustomerId id;
    private String name;
    private Address address;

    public Customer(CustomerId id, String name, Address address) {
        this.id = Objects.requireNonNull(id);
        this.name = Objects.requireNonNull(name);
        this.address = Objects.requireNonNull(address);
    }

    public CustomerId id() {
        return id;
    }

    public void changeName(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        this.name = newName;
    }

    public void changeAddress(Address newAddress) {
        this.address = Objects.requireNonNull(newAddress);
    }
}
```

`CustomerId` represents the customer's identity. When the name or address changes, the identifier remains the same. In a real system, ID generation may be handled by the application, a domain factory, or the system's ID-allocation mechanism. If entities need to be compared immediately upon creation, they should have a stable identity from that moment; if an ID is only assigned when persisted to the database, the unpersisted state must be handled separately.

### 1.2. Comparing Entities

Two entities are considered the same entity when they share the same identity according to the domain's rules, even if their current states differ.

Suppose two `Customer` instances both have `CustomerId = C-100`, but one holds an old name and the other holds a new name. If they represent the same customer, they are still the same entity.

Therefore, entity comparison is usually based on the identifier rather than on all attributes. In Java, if `equals()` and `hashCode()` are overridden for an entity, the rules must be consistent with its identity. One should also avoid using mutable attributes as keys in a `HashSet` or `HashMap`, because mutating such an attribute can prevent the object from being found properly.

### 1.3. Lifecycle and State

An entity typically has a lifecycle governed by the domain. For example, an order may be created, confirmed, paid, shipped, or cancelled. Not every transition is valid: a shipped order may not be allowed to revert to draft status.

Behaviors should be placed where sufficient information exists to protect the entity's rules:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only a draft order can be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This example shows that an entity is not merely a bag of attributes. It can provide behaviors to ensure that its state always obeys business rules.

## 2. What is a Value Object?

A **value object** is an object defined by the values that compose it, with no separate identity that needs to be tracked. Two value objects that have the same values according to the domain's comparison rules are considered equivalent.

Examples:

- `Money(100, VND)` represents a monetary amount.
- `Address("12 Nguyễn Huệ", "Quận 1", "TP. Hồ Chí Minh")` represents an address.
- `DateRange(2026-01-01, 2026-01-31)` represents a date range.
- `Temperature(25, Celsius)` represents a temperature value with a unit.

If two orders share the same shipping address, the model usually does not need to create two separate identities for those two addresses. They are two equivalent values used in different contexts.

### 2.1. Value Equality

A value object is compared by all of its domain-meaningful attributes. For example, two monetary amounts are equivalent only if both the amount and the currency match. `100 USD` does not equal `100 VND`.

In Java, a `record` is often a suitable choice for representing a simple value object because Java automatically generates `equals()`, `hashCode()`, and `toString()` based on the record components.

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        // Normalize so that 10.0 and 10.00 share the same value representation.
        amount = amount.stripTrailingZeros();
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency must match");
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

In this example, `Money` has no identifier. Two objects with the same `amount` and `currency` will be equal according to `equals()`. The addition operation returns a new object, thereby avoiding mutating the original monetary amount.

In real financial applications, rounding rules and decimal places need to be based on the currency and business policy. Decimal normalization in the example only illustrates how to make comparison match the value's meaning.

### 2.2. Immutability

Value objects are typically designed to be immutable: once created, their constituent values do not change. If a new value is needed, the program creates a new object.

Example of an address:

```java
public record Address(
    String street,
    String district,
    String city,
    String postalCode
) {
    public Address {
        if (street == null || street.isBlank()) {
            throw new IllegalArgumentException("Street is required");
        }
        if (city == null || city.isBlank()) {
            throw new IllegalArgumentException("City is required");
        }
    }
}
```

To change a shipping address, the program creates a new `Address` and assigns it to the order. It does not mutate individual fields of the old address object.

Immutability provides several benefits:

- Easier reasoning because values do not change unexpectedly after being passed to another component.
- Ability to share the same object across multiple places with minimal risk of side effects.
- Easier testing and safe use as keys in data structures based on `equals()` and `hashCode()`.
- Ability to validate all invariants immediately when the object is created.

Not every value object is strictly required to be immutable by definition in every language and every system. However, immutability is the preferred design choice because it aligns with the nature of a value and reduces complexity in state management.

## 3. Comparing Entities and Value Objects

| Criterion | Entity | Value Object |
|---|---|---|
| What defines the object | Stable identity | Constituent values |
| Comparison | Compared by identity | Compared by value |
| State changes | Can change over its lifecycle | Usually immutable; changed by creating a new value |
| Lifecycle | Has a lifecycle to track | Usually has no independent lifecycle to track |
| Sharing | Two references can point to the same entity | Equivalent objects are semantically interchangeable |
| Examples | Customer, order, account | Money, address, date range, coordinates |
| Design question | "Is this the same object over time?" | "Are these two values equivalent?" |

Classification should not be based solely on whether an object has many or few fields, whether it is stored in a database, or what noun its class name is. It must be based on business meaning and how the system needs to identify the object.

## 4. A Concept Can Be an Entity or Value Object Depending on Context

There is no fixed list stating that a concept is always an entity or always a value object in every system. Its role depends on the domain and tracking requirements.

### 4.1. Address

In a sales system, a shipping address is usually a value object inside an order. If a customer changes their address, past orders can still retain the address at the time of purchase.

In a postal address management system, an address may need its own identity and lifecycle because it is verified, has history managed, is linked to multiple services, or has an effective status. In that case, the model may treat the address as an entity.

### 4.2. Product

An item in a catalog is usually an entity: it has a product code, description, commercial status, and can change its price or information over time.

An order line may store `ProductId`, product name, and the price at the time of purchase. `UnitPrice` or a snapshot of product information on the order line can be represented as a value object to preserve the transaction values even if the product in the catalog continues to change.

### 4.3. Order Line

`OrderLine` can be a value object if it is simply a combination of product, quantity, and price, with no need for separate identification or independent tracking. It can be replaced by a new value when the quantity changes.

In another domain, an order line may have its own identity if fulfillment, returns, allocation, or change history needs to be tracked per line. In that case, it can be modeled as an entity within the scope of the order.

These examples emphasize that the model must reflect real-world rules. One should not decide an object's kind merely from a familiar name.

## 5. Relationship Between Entities, Value Objects, and Aggregates

In DDD, entities and value objects are often organized inside an **aggregate**. An aggregate is a business consistency boundary: it groups objects that need to protect related invariants within the same unit of change.

An **aggregate root** is the root entity through which external objects access and request changes to the aggregate. It controls the operations needed to maintain the cluster's rules.

For example, `Order` can be an aggregate root containing `OrderLine` instances and value objects such as `Money` and `ShippingAddress`. When adding a line item, the order checks its status, quantity, and related rules before accepting the change.

```text
Order (Aggregate Root / Entity)
├── OrderId (Value Object)
├── Status (Value Object or enum)
├── ShippingAddress (Value Object)
├── Total (Money - Value Object)
└── OrderLine (Entity or Value Object depending on domain)
    ├── ProductId (Value Object)
    ├── Quantity (Value Object)
    └── UnitPrice (Money - Value Object)
```

This diagram only illustrates one possible organization. Whether `OrderLine` is an entity or a value object must be based on identification and lifecycle requirements for the line item. An aggregate root also does not mean every object in the system must be placed under a single root entity.

## 6. How to Identify an Object's Kind in a Domain Model

When analyzing a business concept, you can ask the following questions in sequence:

1. **Does the domain need to distinguish individual instances?** If two objects can have identical attributes yet still be two different individuals, that is a sign of an entity.
2. **Is the object tracked across changes?** If you need to know how the same object changed state, an entity is usually appropriate.
3. **Are two objects with the same value interchangeable?** If yes, a value object is usually the natural choice.
4. **Does the object need to be referenced by a stable identifier?** If identity is an important part of the domain rules, consider an entity.
5. **Does changing one component produce a new value?** If yes, an immutable representation such as a value object can make the model clearer.
6. **Does the object need to exist independently outside its containing object?** If not, it may be a value object belonging to another entity or aggregate.

For example, with `Money`, two amounts with the same figure and currency are interchangeable in calculations, so it is usually a value object. With `Customer`, two customers with the same name and address can still be two different people, so they need separate identities and are usually entities.

## 7. Implementation in Java

Java provides multiple constructs to represent entities and value objects. The choice of construct should serve the domain semantics.

### 7.1. Using record for Value Objects

`record` is well suited for objects that primarily carry data and use value-based comparison. Record components are `final`, and Java automatically generates core methods based on those components.

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
```

`Quantity` both encapsulates an integer and enforces the rule that quantity must be greater than 0. Instead of passing `int` everywhere and repeating checks, the model uses a domain type with clear meaning.

### 7.2. Using class for Entities

Entities usually need to control state and expose behavior. A regular class can be used with an immutable identifier field, state fields, and business methods.

```java
public final class BankAccount {
    private final AccountId id;
    private Money balance;

    public BankAccount(AccountId id, Money openingBalance) {
        this.id = Objects.requireNonNull(id);
        this.balance = Objects.requireNonNull(openingBalance);
    }

    public void deposit(Money amount) {
        this.balance = this.balance.add(amount);
    }

    public AccountId id() {
        return id;
    }

    public Money balance() {
        return balance;
    }
}
```

In this example, `BankAccount` is an entity because an account has its own identity and its balance changes across transactions. `Money` is a value object because each monetary amount is defined by its amount and currency.

This example focuses on distinguishing object kinds. A real banking system needs additional rules such as deposit amount validation, account limits, currencies, transaction ledger entries, and concurrency handling.

### 7.3. Using Dedicated Identifier Types

Instead of using `String` or `UUID` directly everywhere, dedicated identifier types such as `CustomerId`, `OrderId`, and `AccountId` can be created. This prevents accidentally passing an ID between different entity types and makes method signatures easier to understand.

```java
public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}

public Order findOrder(OrderId id) {
    // Find the order by the exact identifier type.
    return repository.findById(id);
}
```

Dedicated identifier types can also contain formatting or validation rules if the domain requires them.

## 8. Persistence and Database Mapping

Entities are usually persisted with a stable identifier so they can be reloaded and identified across sessions. Value objects can be stored as columns in the containing entity's table, a component table, an embedded type, or a JSON structure depending on the technology and querying needs.

For example, the `orders` table may hold shipping address columns (`street`, `district`, `city`) alongside order data. When reading, the application constructs an immutable `ShippingAddress` from those columns.

Several points to keep in mind:

- **A primary key does not automatically determine the domain model.** A table having a primary key does not necessarily mean the corresponding business object is an entity; the key may exist solely for storage.
- **Not every value object needs its own table.** Storage depends on querying patterns, lifecycle, and consistency requirements.
- **Do not let the ORM dictate domain semantics.** ORM annotations or configurations are mapping details; entities and value objects must be determined from business rules.
- **Keep equality rules consistent.** How an ORM creates proxies, lazy-loads, or reconstitutes objects can affect `equals()` and `hashCode()`, so design accordingly for the framework in use.
- **History must be modeled intentionally.** If an order must preserve the price and address at the time of purchase, store those values in the order rather than always referencing the customer's or product's current data.

## 9. Common Mistakes

### 9.1. Treating Every Data Class as an Entity

If every class has an ID and is compared by ID, the model can end up creating many identities with no business meaning. Concepts like money, address, date range, or coordinates are usually easier to understand as value objects.

### 9.2. Treating an Entity as a Data Bag

An entity with only getters and setters can cause business rules to scatter across services or controllers. When appropriate, place behavior and state-transition conditions inside the entity or aggregate to protect invariants.

### 9.3. Using Primitives Instead of Domain Types

Using `int`, `String`, or `BigDecimal` everywhere can make it hard to distinguish `CustomerId` from `OrderId`, or monetary amounts from quantities. Value objects help name and enforce rules in one place.

### 9.4. Allowing Arbitrary Mutation of Value Objects

If an `Address` is shared across multiple entities and then mutated directly, multiple objects can change unexpectedly. Using immutable value objects and replacing them with new values usually avoids this problem.

### 9.5. Comparing Entities by All Attributes

If an entity's `equals()` relies on name, address, or status, a business update can cause the same entity to be treated as a different object. Entity comparison must rely on stable identity according to domain rules.

### 9.6. Equating DTOs with Value Objects

A DTO (*Data Transfer Object*) is designed to transfer data between layers or across system boundaries. A value object is a concept in the domain model that carries business meaning. A DTO may be immutable and have value-based `equals()`, but that does not automatically make it a value object.

## 10. Comprehensive Example: Sales Order

An order model can use both entities and value objects:

| Concept | Typical Kind | Reason |
|---|---|---|
| `Customer` | Entity | A customer has their own identity; name and address can change |
| `Order` | Entity / Aggregate Root | An order has its own ID and state lifecycle |
| `OrderId` | Value Object | Strongly typed identifier value compared by content |
| `Money` | Value Object | Defined by amount and currency |
| `ShippingAddress` | Value Object | Represents the address at the time of delivery |
| `Quantity` | Value Object | Encapsulates quantity and validity rules |
| `OrderLine` | Domain-dependent | Value object if no separate identity is needed; entity if tracked independently |

When a customer places an order, the system can create an `Order` with a new `OrderId`, copy the current shipping address into `ShippingAddress`, and create order lines containing `ProductId`, `Quantity`, and `UnitPrice`. Once the order is confirmed, its status and transaction values must be preserved according to domain rules. If the customer changes their address or a catalog product's price changes, the old order still retains the transaction data from the time of purchase.

This model clarifies the boundary between identity and value: customers and orders are tracked over time; money, addresses, and quantities are compared by value and can be replaced with a new value when needed.

## 11. Key Takeaways

- An entity has its own identity and is tracked across its lifecycle; its state can change while its identity stays the same.
- A value object is defined by its meaningful attributes; two objects with the same values are considered equivalent.
- Entities typically use stable identifiers for comparison; value objects typically use value-based comparison and should be designed as immutable.
- A concept can be an entity or a value object depending on domain rules and context.
- An aggregate root protects invariants within an aggregate; entities and value objects can coexist inside an aggregate.
- Database mapping does not determine whether something is an entity or a value object. Start from business meaning.

## 12. Self-Check Questions

1. Why does a customer remain the same entity even when their name or address changes?
2. Are two `Money` objects with the same amount but different currencies equal? Explain.
3. Why are value objects typically designed to be immutable?
4. Give one case where `Address` is a value object and one case where an address could be modeled as an entity.
5. Should `OrderLine` be an entity or a value object? What requirements determine that choice?
6. Is a primary key in a database table enough to conclude that a concept is an entity in the domain model?
7. Distinguish between a DTO and a value object.
8. Inside an `Order` aggregate, why should changes to order lines go through the aggregate root when they affect the order's invariants?
