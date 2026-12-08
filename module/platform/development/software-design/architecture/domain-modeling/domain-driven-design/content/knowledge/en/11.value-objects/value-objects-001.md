# Value Object: Meaning Defined by Value

In Domain-Driven Design (DDD), a **Value Object** is a domain object identified by the values of its constituent attributes rather than by a separate identifier. Two `Money` values with the same amount and the same currency are typically considered equivalent; two addresses with the same components according to the domain's comparison rules can also be the same value.

Value Objects are typically immutable: once created, their attributes are not modified directly. If a change is needed, we create a new value. This design helps group data that carries business meaning together with its validation rules and related operations, avoiding passing around disconnected primitive types and repeating logic in multiple places.

## 1. What is a Value Object?

A Value Object represents a concept defined by the entirety of its constituent values. It does not need an independent identity for the business to track over time.

Examples:

- `Money`: amount and currency.
- `Address`: address components according to the domain's rules.
- `DateRange`: the start and end points of a time period.
- `EmailAddress`: an email address normalized according to the application's rules.
- `Quantity`: a quantity accompanied by a unit of measure.
- `Percentage`: a percentage rate with domain rules for valid range and precision.

When two `Money` values are both 100,000 VND, they can be considered equal if the domain's currency rules define them that way. If one value is 100,000 VND and the other is 100,000 USD, they are not equal even though the numeric part is identical.

A Value Object can contain multiple attributes. What matters is that its meaning comes from the combination of those values, not from an identifier distinguishing individual instances.

## 2. Comparing Value Object and Entity

Entities and Value Objects are both building blocks of the domain model, but they differ in how they are identified:

| Criterion | Entity | Value Object |
| --- | --- | --- |
| Identification | Stable identity | Values of its attributes |
| Comparison | Same identifier within the same type and context | Same values according to equality rules |
| Mutation | Can change through behavior over its lifecycle | Usually immutable; replaced with a new value |
| Lifecycle | Can be tracked independently | Usually depends on the Entity or Aggregate that owns it |
| Examples | `Customer`, `Order`, `Invoice` | `Money`, `Address`, `DateRange` |

Two customers with the same name and address are still two distinct Entities if they have different `CustomerId`s. Conversely, two `Address` Value Objects with the same components and normalization rules can be considered equivalent even when created as two separate instances.

A concept can be an Entity in one context and a Value Object in another. For example, a shipping address stored as a value on an order can be a Value Object; an address management system with history, ownership, and its own lifecycle can model each address as an Entity. Base the decision on the business needs of the bounded context.

## 3. Equality: When Are Two Value Objects Equal?

For Value Objects, equality is typically based on all attributes that carry meaning in its definition. If two values have the same components according to domain rules, they are considered equivalent.

For example, with `Money`:

| Value A | Value B | Equal? | Reason |
| --- | --- | --- | --- |
| 100 USD | 100 USD | Yes | Same amount and currency |
| 100 USD | 100 EUR | No | Different currency |
| 100.0 USD | 100.00 USD | Yes, if the domain normalizes precision the same way | Different decimal representation but same monetary value |
| 100 USD | 101 USD | No | Different amount |

Equality rules must be clearly defined. For some data types, different representations can carry the same meaning. For example, `BigDecimal("10.0")` and `BigDecimal("10.00")` have the same numeric value when using `compareTo`, but `BigDecimal`'s `equals` treats scale as part of equality. If `BigDecimal` is used in a record without normalization, the generated equality may not match the monetary meaning the domain expects.

Not every attribute needs to participate in equality. Only attributes that constitute the meaning of the Value Object should be used. A note field for display or technical metadata may not belong to the domain value.

## 4. Immutability Protects Values

Value Objects are typically designed to be immutable so callers can share and pass them around without worrying about another place silently modifying their contents.

For example, if an order is using `Money(100, USD)`, adding a fee should produce a new `Money`. The original value remains unchanged. This makes calculations easier to trace and reduces aliasing bugs — where multiple objects hold references to the same mutable object.

An immutable Value Object typically has the following characteristics:

- Fields are `private final` or record components.
- No setters or methods that mutate content in place.
- Invariants are validated upon instantiation.
- Operations return a new Value Object.
- If it contains a mutable collection or object, it must make a defensive copy and never expose a modifiable reference.

Java `record` is a convenient choice for many Value Objects because it provides a constructor, accessors, `equals()`, `hashCode()`, and `toString()` based on its components. However, a record is only shallowly immutable: if a component is a mutable `List`, the list's contents can still be modified unless copied and protected.

## 5. Java Example: Money

`Money` is a common Value Object because an amount always needs to accompany its currency. Using `BigDecimal` represents decimal numbers more accurately than `double` for monetary calculations.

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount is required");
        Objects.requireNonNull(currency, "currency is required");

        // Normalize scale so 10.0 and 10.00 have the same value representation.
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

    public Money multiply(BigDecimal factor) {
        Objects.requireNonNull(factor, "factor is required");
        return new Money(amount.multiply(factor), currency);
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other is required");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
```

Usage example:

```java
Money unitPrice = new Money(new BigDecimal("125.50"), Currency.getInstance("USD"));
Money shippingFee = new Money(new BigDecimal("8.00"), Currency.getInstance("USD"));

Money total = unitPrice.add(shippingFee);
// total is 133.5 USD; unitPrice and shippingFee remain unchanged.
```

This snippet illustrates addition, subtraction, and multiplication within the same currency. It intentionally does not perform automatic currency conversion or apply rounding rules implicitly. In real business domains, exchange rate conversion requires an explicit rate source, effective timestamp, and rounding policy; rounding according to the currency's decimal places must also be determined by domain policy. `stripTrailingZeros()` resolves common scale differences in equality, but it does not replace accounting or persistence rules.

If the domain forbids negative amounts for a concept like `UnitPrice`, you can create a dedicated Value Object or add validation to that type. You should not enforce a rule that "every Money must be non-negative" if the business also handles refunds, adjustments, or negative balances.

## 6. Other Value Object Examples

### 6.1. Address

`Address` can consist of street number, street, city, region, postal code, and country. The components are treated as a single whole value according to the domain's rules.

```java
import java.util.Locale;

public record Address(
    String line1,
    String city,
    String postalCode,
    String countryCode
) {
    public Address {
        line1 = requireText(line1, "line1");
        city = requireText(city, "city");
        postalCode = postalCode == null || postalCode.isBlank()
            ? null
            : postalCode.trim();
        countryCode = requireText(countryCode, "countryCode").toUpperCase(Locale.ROOT);
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value.trim();
    }
}
```

This is a simplified example. Postal codes are not mandatory in every country, address normalization rules can differ, and verifying deliverability may require an external service. Only place in the constructor the invariants that the Value Object itself can reliably enforce.

When a customer changes their address, the `Customer` Entity can receive a new `Address`:

```java
customer.changeAddress(new Address(
    "12 Nguyen Hue",
    "Ho Chi Minh City",
    "700000",
    "VN"
));
```

The Entity retains its identity; the address value is replaced. If address history is needed, the business can store versions or a separate history concept instead of making `Address` mutable.

### 6.2. DateRange

A `DateRange` can represent a time period with a start date and an end date. The constructor can protect the invariant that `start` is not after `end`. Operations such as `contains(date)`, `overlaps(other)`, or `intersection(other)` can live inside the Value Object because they belong to the meaning of a date range.

### 6.3. Quantity

`Quantity` can combine a numeric value with a unit of measure, such as 5 kg or 3 pieces. If only a `BigDecimal` and a separate unit string are stored, the system could accidentally add 5 kg to 3 pieces. The Value Object can verify unit compatibility and provide addition, comparison, or unit conversion according to supported rules.

## 7. Placing Validation and Rules in the Right Place

A Value Object is the right place to protect the intrinsic invariants of the value itself. For example:

- `EmailAddress` must not be empty and must satisfy the format accepted by the domain.
- `DateRange` must have a valid chronological order.
- `Money` must have an amount and a currency; addition requires the same currency.
- `Percentage` must conform to the valid range defined by the business.
- `Quantity` must have a valid unit of measure and must not be negative if that concept requires it.

However, not every rule related to a Value Object belongs in its constructor. For instance, an address may be structurally valid yet undeliverable to a specific area; this depends on the shipping service, timing, and delivery policy. Such rules belong in an appropriate domain service or application workflow.

Distinguish between two kinds of checks:

1. **Intrinsic invariants:** always true for every valid instance of the Value Object, and can be checked upon creation.
2. **Contextual rules:** depend on an Entity, contract, time, or external data; must be checked where sufficient information is available.

You should not create an invalid `Address` and hope every caller remembers to validate it. Conversely, you should not force `Address` to query a database or call a shipping API to verify deliverability itself.

## 8. Avoiding Primitive Obsession with Value Objects

Primitive Obsession occurs when domain concepts are represented by primitive types such as `String`, `int`, `long`, or `BigDecimal` even though they have distinct meaning and rules.

Consider a method:

```java
void createShipment(String orderId, String postalCode, BigDecimal weight);
```

A reader cannot easily tell which format `orderId` can take, which country `postalCode` belongs to, or whether `weight` is in kg or lb. Passing strings in the wrong order may also go undetected by the compiler.

Meaningful domain types can be used instead:

```java
void createShipment(OrderId orderId, PostalCode postalCode, Weight weight);
```

These types make the method contract clearer while providing a place to enforce rules. You do not need to create a Value Object for every primitive variable; only create one when the concept has domain meaning, invariants, or behavior worth representing.

## 9. Value Objects in Entities and Aggregates

Value Objects are often part of an Entity or Aggregate. The Entity owns the value and can replace it with a new value when the business allows.

Example:

```java
public final class Customer {
    private final CustomerId id;
    private Address address;

    public Customer(CustomerId id, Address address) {
        this.id = Objects.requireNonNull(id);
        this.address = Objects.requireNonNull(address);
    }

    public void changeAddress(Address newAddress) {
        this.address = Objects.requireNonNull(newAddress);
    }
}
```

`Customer` is an Entity because it has its own identity and lifecycle. `Address` is a Value Object because its meaning comes from its address components. Changing the address does not create a new customer.

An Aggregate can contain multiple Value Objects to protect invariants. For example, `Order` can hold `Money` for the total amount, `ShippingAddress` for the delivery address, and `Quantity` for each line item's quantity. The Aggregate controls when values are changed and ensures aggregate-level rules are upheld.

## 10. Value Objects and Collection Data

A Value Object can contain a list or set if that collection is part of the value's meaning. However, mutable collections can break immutability if modified from outside.

For example, if a `Route` consists of a list of stops, the constructor should copy the list and the accessor must not expose a modifiable collection:

```java
public record Route(List<Stop> stops) {
    public Route {
        stops = List.copyOf(stops);
        if (stops.isEmpty()) {
            throw new IllegalArgumentException("Route must contain a stop");
        }
    }
}
```

`List.copyOf` creates an unmodifiable list and rejects `null` elements. However, this is a shallow copy: if `Stop` is mutable, the contents of individual elements can still change. Therefore, elements inside a collection-based Value Object should also be immutable or copied appropriately.

## 11. Persisting and Transferring Value Objects

Value Objects belong to the domain model and do not depend on how they are stored. Depending on needs, they can be mapped as:

- One or more columns in the same table as the owning Entity.
- A JSON column or embedded structure.
- A custom database data type if the database engine supports it.
- Part of a message or API contract after being converted to an appropriate transfer type.

For example, `Money` can be stored as two columns `amount` and `currency_code`; `Address` can be stored as address columns within the `Customer` record. Whether a separate table exists is a persistence decision, not what determines whether a Value Object has identity.

When sending a Value Object over an API or message, you must define the format, unit, precision, and contract version. You should not serialize internal objects directly if doing so exposes implementation details or couples consumers to an unstable structure.

## 12. When Should You Use a Value Object?

A concept is usually a good fit for a Value Object when:

- Its meaning is defined by its constituent values.
- The business does not need to track a separate identity for it.
- It has related validation, normalization, or operational rules.
- It is frequently passed as a value between Entities or methods.
- Changing it can be expressed by replacing the old value with a new value.

For example, `Money`, `Address`, `DateRange`, `Coordinates`, `Quantity`, `Percentage`, and `EmailAddress` are often suitable, depending on context.

Do not use a Value Object if the business needs to track individual instances over time, distinguish objects with identical attributes, or manage an independent lifecycle. In that case, the concept may be better modeled as an Entity.

## 13. Common Mistakes When Designing Value Objects

**Making a Value Object mutable.** Setters or modifiable collections allow the value to change after being shared. Design for immutability and make defensive copies when needed.

**Failing to define equality according to domain meaning.** For example, `Money` may be compared incorrectly due to `BigDecimal` scale, or `Address` may be treated as different just because of insignificant whitespace. Specify normalization and equality clearly.

**Using one generic type for different concepts.** `String` can represent `CustomerId`, `OrderId`, `PostalCode`, and `EmailAddress`. Dedicated types reduce argument-swapping mistakes and express intent.

**Putting externally dependent rules inside a Value Object.** An `Address` should not call a shipping service itself to check deliverability. Keep intrinsic invariants in the Value Object and contextual rules in the appropriate place.

**Creating a class for every primitive.** Wrapping an `int` in a class without domain meaning, invariants, or behavior may only bloat the codebase. Create a Value Object only when it clarifies the model.

**Confusing Value Objects with database tables.** Storing a Value Object in separate columns or a separate table does not automatically make it an Entity. Identity is decided by the business domain.

**Sharing Value Objects across bounded contexts without checking semantics.** `Money`, `Address`, or `Quantity` may have different rules across contexts. Only share types or contracts when their definitions truly align.

## 14. Value Object Design Process

When you identify a concept that could be a Value Object, follow these steps:

1. **Identify business meaning:** ask what this concept represents and in what situations it is used.
2. **Identify constituent components:** list which attributes define the value and which are merely metadata.
3. **Define equality:** determine when two values are considered equivalent, including normalization rules.
4. **Document invariants:** identify the conditions that must always hold true for a valid instance.
5. **Choose immutability:** use final fields or records, avoid setters, and protect mutable collections.
6. **Place related behavior:** put operations, comparisons, or checks belonging to the value itself inside the Value Object.
7. **Separate intrinsic and contextual rules:** do not let the Value Object depend on external services or repositories.
8. **Integrate into Entity/Aggregate:** determine who owns the value and when it can be replaced.
9. **Decide persistence and communication mapping:** choose persistence or serialization approaches without altering domain meaning.
10. **Test:** verify equality, hash code, validation, operations, and immutability.

## 15. Testing Value Objects

Testing should focus on the value and its rules:

| Case | Expected Result |
| --- | --- |
| Two `Money` instances with same amount and currency | Equal |
| Two `Money` instances with same amount but different currency | Not equal |
| Adding two `Money` instances with same currency | Returns a new value with the exact sum |
| Adding two `Money` instances with different currencies | Rejected if no conversion rule exists |
| Creating `DateRange` with start date after end date | Rejected |
| Creating `Address` missing a required field | Rejected |
| Mutating the input collection after creating `Route` | Does not alter the internal list of `Route` |
| Changing a value inside the Entity owning the VO | The Entity's identity does not change |

In addition to checking results, verify that `equals()` and `hashCode()` are consistent so the Value Object works properly in collections like `HashSet` or as keys in a `HashMap`.

## 16. Key Principles to Remember

A Value Object represents a concept whose meaning is defined by the values of its attributes. It is typically immutable, uses value-based equality, and is the right place to protect intrinsic invariants as well as provide operations belonging to that concept.

Use Value Objects to replace scattered groups of primitives with meaningful domain types, distinguish them from Entities based on identity, and share them across bounded contexts only when their semantics truly match. When designed properly, Value Objects help code express the business domain more accurately, reduce invalid states, and make calculations or rules easier to test.
