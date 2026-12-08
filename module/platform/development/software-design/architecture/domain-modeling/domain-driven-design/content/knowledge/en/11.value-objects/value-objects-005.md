# Replacing the Whole Value Instead of Mutating Individual Attributes

In Domain-Driven Design (DDD), a **Value Object** represents a business concept defined by the values of its attributes, not by a separate identity. An address, time period, monetary amount, or coordinate is typically recognized by its contents. When one of the constituent values changes, we create a new Value Object representing the complete value and replace the old value wherever it is held.

This approach usually goes hand in hand with *immutability*: once created, a Value Object does not have its internal attributes modified. Changes are represented by a new object that has been fully validated. Consequently, the domain model avoids invalid intermediate states, related rules are validated together, and value comparisons become straightforward to understand.

For example, when a customer changes their shipping address, the system creates a new `Address` from all required details and assigns it to the order. The order remains the same entity with the same identity; only the address value it references is replaced. This lesson explains that principle, how to apply it in Java, and what to watch out for when updating, persisting, and testing Value Objects.

## 1. A Value Object Is Defined by Value

A Value Object describes a domain attribute or concept through data and the meaning of that data. Two Value Objects of the same type with identical component values are normally considered equal, even if created at different times or in different memory locations.

Examples:

- `Money(150000, VND)` represents a monetary amount.
- `DateRange(2026-11-01, 2026-11-30)` represents a time period.
- `Address(...)` represents a shipping address.
- `GeoPoint(10.78, 106.69)` represents a geographic location.
- `EmailAddress("a@example.com")` represents a valid email address according to domain rules.

A Value Object has no separate business identity. If an address changes its street number, we do not need to track "the old address transformed into the new address" as an entity with its own lifecycle. We simply need the new address value, unless the business requires storing address history as an independent concept.

This differs from an Entity. An `Order` remains the same order even if its shipping address, status, or notes change. An Entity has a stable identity; a Value Object describes a value that the entity uses.

## 2. Why Replace the Whole Value Object?

Suppose an address consists of street number, street, ward, city, and postal code. If the object allows mutating each attribute independently, the system can observe a partially updated state:

1. The street number has changed, but the street is still the old one.
2. The ward has changed, but the city has not yet changed.
3. The postal code no longer matches the new area.
4. A cross-attribute rule is violated during the interval between updates.

If `Address` is immutable, changes occur in a clear sequence:

1. Gather all components of the new address.
2. Create a new `Address`.
3. Validate rules across the entire value.
4. Only when the new object is valid, replace the old reference with the new reference.

```mermaid
flowchart TD
    A[Current Address] --> B[Receive new address details]
    B --> C[Create new Address]
    C --> D{Valid value?}
    D -->|No| E[Reject change]
    D -->|Yes| F[Replace reference in Entity]
    F --> G[Entity holds new Address]
```

Creating a new value prevents the system from mutating an object currently referenced in multiple places. Every place continues to hold a reference to the old value until updated through its own workflow. The old value is never silently altered.

## 3. Immutability and Replacement Are Complementary

**Immutability** is a property of a Value Object: internal state does not change after creation. **Replacement** is how the model expresses a change: create a new value and swap out the old value at the owning site.

These two ideas reinforce each other:

- Value Objects have no setters to mutate attributes after creation.
- Transforming methods, if any, return a new Value Object.
- The owning Entity or Aggregate replaces the reference after validating rules.
- The old object retains its value and can be used for comparison or history if needed.

Not every object in the system must be immutable. Entities typically have state that changes over their lifecycle. However, Value Objects should generally be immutable because their identity *is* the set of values they represent.

## 4. Bad Example: Mutating Individual Attributes of a Value Object

An address class with setters for each field might be written like this:

```java
public class Address {
    private String street;
    private String ward;
    private String city;
    private String postalCode;

    public void setStreet(String street) {
        this.street = street;
    }

    public void setWard(String ward) {
        this.ward = ward;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

This code allows creating an empty `Address` or mutating it into an inconsistent state. A caller could update `street` and forget to update `ward` or `postalCode`. Rules become scattered across multiple setters and hard to enforce together.

The problem is not just having many setters. The problem is updating a business concept piecemeal without a single validation point for the entire value.

## 5. Creating Immutable Value Objects in Java

Java `record` suits many Value Objects because it provides a constructor, accessors, and component-based `equals`/`hashCode`. Records do not automatically guarantee valid data or deep immutability, so validation and guarding mutable components are still necessary.

### 5.1. Address Example Using record

```java
package com.example.sales.domain;

import java.util.Locale;
import java.util.Objects;

public record Address(
        String street,
        String ward,
        String city,
        String postalCode,
        String countryCode
) {
    public Address {
        street = requireText(street, "street");
        ward = requireText(ward, "ward");
        city = requireText(city, "city");
        postalCode = requireText(postalCode, "postalCode");
        countryCode = requireText(countryCode, "countryCode").toUpperCase(Locale.ROOT);
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field + " must not be null");
        String normalized = value.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return normalized;
    }

    public Address withPostalCode(String newPostalCode) {
        return new Address(
                street,
                ward,
                city,
                newPostalCode,
                countryCode
        );
    }
}
```

Once created, `Address` has no setters. The `withPostalCode` method does not modify the current object; it creates a new object with the new postal code while keeping the remaining components unchanged. The constructor re-runs all validation.

`withPostalCode` is a convenient helper when the business genuinely allows changing that single value on its own. If changing one component entails changing others, accept the full details and reconstruct the entire `Address` rather than keeping a single-field update method.

### 5.2. Creating a New Value via Constructor

Not every Value Object needs `with...` methods. A clear approach is creating a new object directly:

```java
Address newAddress = new Address(
        "25 Nguyen Hue",
        "Ben Nghe",
        "Ho Chi Minh City",
        "700000",
        "VN"
);
```

The advantage is that callers must supply all required components. The drawback is that if a Value Object has many fields, repeating unchanged values can be verbose. You can use factories or copy methods to improve readability, as long as the resulting object is still a complete, valid value.

## 6. Replacing Value Objects Inside an Entity

An Entity can change its own state. What matters is that the Entity does not mutate attributes inside the Value Object; it replaces the entire reference after validating business rules.

```java
package com.example.sales.domain;

import java.util.Objects;

public class Order {
    private final OrderId id;
    private Address shippingAddress;
    private OrderStatus status;

    public Order(OrderId id, Address shippingAddress) {
        this.id = Objects.requireNonNull(id);
        this.shippingAddress = Objects.requireNonNull(shippingAddress);
        this.status = OrderStatus.DRAFT;
    }

    public void changeShippingAddress(Address newAddress) {
        Objects.requireNonNull(newAddress, "newAddress must not be null");

        if (status == OrderStatus.SHIPPED || status == OrderStatus.DELIVERED) {
            throw new IllegalStateException(
                    "Cannot change shipping address after shipment"
            );
        }

        this.shippingAddress = newAddress;
    }

    public Address shippingAddress() {
        return shippingAddress;
    }
}
```

In this example:

- `Order` is an Entity because it has an `OrderId` and its own lifecycle.
- `Address` is a Value Object because it is defined by its address components.
- `Order.changeShippingAddress` is the business behavior deciding when the address may be changed.
- When valid, the entity replaces the `shippingAddress` reference with a new `Address`.
- The old address is not mutated, and other references to it continue to see the old value.

If domain events need to be emitted, the entity or aggregate can record `ShippingAddressChanged` after the change succeeds. Events should describe changes that have been accepted, not be raised before business rules are checked.

## 7. Replacing the Whole Value Protects Invariants

An invariant is a condition that must always hold for the model within its protected boundary. A Value Object can have invariants spanning multiple attributes.

For example, `DateRange` has a start point and an end point. A rule may require the start date not to be after the end date. If fields were mutated individually, an intermediate state could violate the rule.

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                    "start must be on or before end"
            );
        }
    }

    public DateRange moveTo(LocalDate newStart, LocalDate newEnd) {
        return new DateRange(newStart, newEnd);
    }
}
```

The `moveTo` method creates a new date range and the constructor verifies both endpoints. There is never a moment where the old object is only half-updated.

### 7.1. Changes Involving Relationships Across Multiple Attributes

Suppose a `Measurement` Value Object consists of a value and a unit. Changing from meters to centimeters by altering only the number without updating the unit corrupts the meaning. Create a new `Measurement` with both the appropriate value and unit.

Similarly:

- Changing an account number may require changing the bank or branch.
- Changing a country code may change postal code validation rules.
- Changing a currency may require conversion and rounding rules.
- Changing a time zone may affect how a local timestamp is interpreted.

When attributes have business relationships, recreating the whole value allows validating them together in the same context.

## 8. Value Objects Can Provide Operations Returning New Values

Immutability does not mean a Value Object only has getters. It can provide business behaviors as long as they do not mutate internal state.

### 8.1. Money Example

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        amount = amount.stripTrailingZeros();
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(amount.subtract(other.amount), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
```

`add` and `subtract` return a new `Money`. They do not add to or subtract from the current object's `amount` directly. The constructor normalizes numeric representation to avoid unnecessary scale differences in this example.

In a real financial system, precision, rounding rules, decimal places per currency, and exchange rate handling must also be specified. Do not choose arbitrary rounding rules inside a Value Object when the policy belongs to the business or product.

### 8.2. Operation Usage Example

```java
Money price = new Money(new BigDecimal("125.00"), Currency.getInstance("USD"));
Money tax = new Money(new BigDecimal("10.00"), Currency.getInstance("USD"));

Money total = price.add(tax);
```

`price` and `tax` remain unchanged. `total` is a new Value Object representing the result. This lets calculations be composed, tested, and recorded without mutating input data.

## 9. Collection-Containing Value Objects Must Also Be Immutable

A Value Object can contain a list or set. Marking the reference `final` is not enough if the underlying collection remains mutable. Defensive copying on input is required, and modifiable collections must not be exposed.

```java
import java.util.Set;

public record ProductTags(Set<String> values) {
    public ProductTags {
        values = Set.copyOf(values);
    }

    public ProductTags withAdded(String tag) {
        Set<String> updated = new java.util.HashSet<>(values);
        updated.add(tag);
        return new ProductTags(updated);
    }
}
```

`Set.copyOf` creates a set that cannot be modified via the returned reference. `withAdded` creates a new set, adds the value, and constructs a new `ProductTags`. The original object remains unchanged.

If element order carries business meaning, use an ordered collection and protect its immutability accordingly. If elements themselves can change state, shallow collection copying does not make those elements immutable; use immutable Value Objects or deep copying as needed.

## 10. Replacing Values Inside an Aggregate

An Aggregate is the consistency boundary of the domain model. The Aggregate Root protects invariants and coordinates state transitions. Value Objects inside an aggregate are typically replaced through methods on the root so all business conditions are checked in one place.

For example, `Order` is the Aggregate Root and `Address` is a value belonging to the order. The application layer should not fetch the address and mutate its fields directly. It sends a change request to the aggregate:

```java
public void updateShippingAddress(ChangeShippingAddress command) {
    Address replacement = new Address(
            command.street(),
            command.ward(),
            command.city(),
            command.postalCode(),
            command.countryCode()
    );

    order.changeShippingAddress(replacement);
}
```

In this example, the application layer converts input data into a valid Value Object, while the aggregate decides whether the change is permitted given the order's status. Depending on the design, constructing the Value Object may also happen inside a factory or an aggregate method.

Consumers should never be allowed to modify an attribute of a Value Object inside an aggregate via public setters. Doing so bypasses the Aggregate Root's invariant protection.

## 11. Partial Updates from an API While Still Replacing the Complete Value Object

A UI or API may send a partial update request, such as changing only the postal code. This is an exchange format at the application/presentation layer; it does not force the domain model to expose setters for mutating the Value Object.

This can be handled as follows:

1. Load the current entity or aggregate.
2. Read the current Value Object.
3. Combine the new data with retained components according to API semantics.
4. Create a new Value Object and validate all invariants.
5. Invoke the aggregate's behavior to replace the value.
6. Persist the aggregate within an appropriate transaction boundary.

Example DTO for a partial update request:

```java
public record ChangePostalCodeRequest(String postalCode) {}

public void handle(ChangePostalCodeRequest request, Order order) {
    Address current = order.shippingAddress();
    Address replacement = current.withPostalCode(request.postalCode());
    order.changeShippingAddress(replacement);
}
```

For a change affecting only the postal code, `withPostalCode` produces a complete new address. If changing a country or region code causes other fields to require updates, the API should accept sufficient information or the application layer must apply business-defined merge rules.

### 11.1. Distinguishing Omitted Fields, Nulls, and Empty Values

A partial update API must clearly specify:

- Omitted field: keep the current value or apply a default?
- Field present with `null`: clear the value, indicate unknown, or reject as invalid?
- Empty string field: treated as clearing the value or as invalid data?
- Field present with a new value: are cross-attribute checks needed?

Do not use an ambiguous DTO and leave the domain to guess. Translate patch requests into explicit business commands before creating a new Value Object.

## 12. Value Object Replacement and Data Persistence

In the domain model, a Value Object is replaced as a complete value. Physical storage may differ depending on the ORM and database.

For example, `Address` can be stored as multiple columns in the `orders` record:

```text
orders
------------------------------------------------
order_id
shipping_street
shipping_ward
shipping_city
shipping_postal_code
shipping_country_code
```

Having multiple columns does not mean the domain must allow updating individual fields independently. The persistence mapper can read the columns into an `Address` and write all components when the value is replaced.

### 12.1. Embedded Value Objects

With ORMs supporting embedded mapping, Value Object attributes can be mapped directly into the owning entity or aggregate root's table. Configure mappings to avoid introducing an unnecessary independent identity or lifecycle.

### 12.2. Storing Value Objects as JSON or Separate Structures

Some Value Objects have variable structure or are stored as JSON/documents. Consider querying, indexing, migrations, and data validation needs. Regardless of storage format, the domain should reconstitute a complete, valid value.

### 12.3. Value History

If the business needs to know previous addresses, previous prices, or previous terms, do not keep a mutable reference and modify it. You can store snapshots, a change log, or a separate history entity depending on requirements. Immutable Value Objects naturally preserve prior values, though the system still needs a persistence mechanism to query history after the process ends.

## 13. Comparing Value Object and Entity

| Criterion | Value Object | Entity |
|---|---|---|
| Identification | Set of attribute values | Stable identity |
| Equality | Compared by value | Usually compared by identity |
| Mutation | Create a new value and replace | Same entity changes state via behavior |
| Own lifecycle | Usually none | Has a business lifecycle |
| Examples | Money, Address, DateRange | Order, CustomerAccount, Shipment |
| Rules | Protects validity of the whole value | Protects behavior and invariants of entity/aggregate |

An address is typically a Value Object on an order. Yet if the business manages "delivery locations" with an identifier, history, verification status, and multiple orders referencing them, that concept may need to be modeled as an Entity. The decision depends on business meaning and lifecycle, not on the name.

## 14. Benefits of Whole-Value Replacement

### 14.1. Avoiding Invalid States

Constructors or factories validate all components before creating the object. Callers cannot construct a valid Value Object and then gradually mutate it into an invalid state through setters.

### 14.2. Model-Level Atomicity of Changes

The Entity swaps a single reference after the new Value Object is successfully constructed. Value components are never observed in a half-updated state. This is atomicity at the model level; it does not replace database transactions or guarantee thread safety for the entire aggregate on its own.

### 14.3. Easy Sharing and Reuse

Multiple objects can reference the same immutable Value Object without worrying that one place mutating it will unexpectedly affect others. No defensive copying is needed solely to guard against mutation if the value is truly immutable.

### 14.4. Easy Testing

Constructors, factories, and operations can be tested via input/output. There is no need to test sequences of setter calls or intermediate states.

### 14.5. Easy Comparison and Change Tracking

Because Value Objects do not change, comparing the old and new values reveals whether contents actually changed. This is useful when emitting domain events, writing audit logs, or avoiding redundant updates.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using setters for every Value Object field | Can create intermediate or invalid states | Create new objects via constructor/factory |
| Marking a field `final` while holding a mutable collection | External callers can still modify contents | Defensive copy and immutable collections |
| Letting application code mutate internal attributes directly | Bypasses aggregate behavior and invariants | Call Aggregate Root behavior to replace the value |
| Replacing only one field despite related fields | Attributes become inconsistent | Create a new value from all related information |
| Confusing partial API updates with partial domain mutation | DTO and domain model responsibilities get mixed | Merge patches in application layer, then build a complete Value Object |
| Assuming every object must be immutable | Entities lose the ability to express lifecycle | Distinguish Entities from Value Objects |
| Creating tiny Value Objects for every field | Extra classes without adding meaning | Only create VOs when there is a clear concept, rule, or benefit |
| Assuming immutability guarantees thread safety | Ignores concurrency, transactions, and safe publication | Control concurrency at aggregate, repository, and infrastructure levels |
| Using Value Objects for data needing separate identity/history | Loses lifecycle management | Consider Entity modeling when the business needs identity |

## 16. Testing Value Objects and Replacement Behavior

Test both the immutability of the Value Object and the replacement rules on the Entity/Aggregate.

### 16.1. Testing Immutability

```java
@Test
void withPostalCodeReturnsNewAddressAndKeepsOriginalUnchanged() {
    Address original = new Address(
            "25 Nguyen Hue", "Ben Nghe", "HCMC", "700000", "VN"
    );

    Address changed = original.withPostalCode("710000");

    assertEquals("700000", original.postalCode());
    assertEquals("710000", changed.postalCode());
    assertNotSame(original, changed);
}
```

### 16.2. Testing Invariants

```java
@Test
void dateRangeRejectsStartAfterEnd() {
    assertThrows(IllegalArgumentException.class, () ->
            new DateRange(
                    LocalDate.of(2026, 12, 1),
                    LocalDate.of(2026, 11, 1)
            )
    );
}
```

### 16.3. Testing Aggregate Root Rules

```java
@Test
void cannotChangeShippingAddressAfterShipment() {
    Order order = anOrderInStatus(OrderStatus.SHIPPED);
    Address replacement = anAddress("710000");

    assertThrows(
            IllegalStateException.class,
            () -> order.changeShippingAddress(replacement)
    );
}
```

The helper methods in these test examples are project-defined fixtures. Beyond happy paths, test null inputs, blank data, boundary values, mutating input collections after creation, and equality/hash code.

## 17. When Should You Not Use Value Object Replacement?

If a concept needs its own identity and lifecycle, it may not be a Value Object. For example, a bank account has an account number, verification status, change history, and ownership. If you only represent the account number and bank as a value on a profile, `BankAccountDetails` can be a Value Object. If the business manages the account as a distinct entity, it may be an Entity.

Additionally, some technical data may be updated in a mutable pipeline for performance or library requirements. You do not need to apply Value Objects to every data structure. Choose immutability where it clarifies semantics and protects rules, rather than imposing it as a formalistic rule.

If a Value Object holds large data or recreation is expensive, measure before optimizing. Persistent data structures or splitting the concept along domain boundaries may help. Avoid reverting to uncontrolled mutation purely out of unmeasured performance concerns.

## 18. Checklist for Replacement-Oriented Value Object Design

Before finalizing a Value Object, check:

- [ ] The concept is identified by value rather than identity.
- [ ] Constructors or factories create a complete and valid value.
- [ ] No setters mutate attributes after creation.
- [ ] Transforming operations return new objects.
- [ ] Related attributes are validated together.
- [ ] Mutable collections or child objects are defensively copied when needed.
- [ ] Equality and hash code reflect value meaning.
- [ ] Entities/Aggregates replace Value Objects through rule-enforcing behaviors.
- [ ] API patches are converted into complete domain values at the application boundary.
- [ ] Persistence mapping reconstitutes and stores values according to their semantics.
- [ ] Valid, invalid, and boundary cases are tested.
- [ ] You have evaluated whether the concept genuinely needs its own identity or history.

## 19. Connecting to Other DDD Concepts

Value Objects are typically contained inside Entities or Aggregates. Immutability enables the Aggregate Root to swap in a value after checking invariants while reducing the risk of part of the model changing outside its control. Repositories persist and reconstitute Aggregates with complete Value Objects; Domain Events can describe that a business value changed when that change matters to other parties.

In the Ubiquitous Language, Value Object names should express concepts recognized by domain experts, such as `Money`, `DeliveryAddress`, `BillingPeriod`, or `CreditLimit`. When these concepts are modeled properly, source code expresses domain rules more clearly and readers do not have to infer meaning from scattered groups of fields.

Replacing the whole Value Object keeps values complete and valid at all times. Entities can still evolve over their lifecycle, while every Value Object they hold is a consistent value at the moment it was assigned. This is a foundation that makes the domain model easier to understand, easier to test, and safer to evolve.
