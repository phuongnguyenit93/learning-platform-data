# Invariants, Validity, and Creating a Value Object

In Domain-Driven Design (DDD), a **Value Object** represents a concept defined by the values of its attributes rather than by a separate identifier. For example, monetary amounts, date ranges, addresses, or quantities are often well suited to be modeled as value objects.

A useful value object must ensure that every created instance is in a valid state as defined by the domain. If `Money` could hold a null currency, `DateRange` could have an end date before its start date, or `Quantity` could have a negative value even though the business forbids it, consuming classes would have to perform repeated checks on their own. Over time, rules become scattered and an invalid object can propagate deep into the system.

Therefore, value objects are typically designed to be immutable and to protect their intrinsic invariants at creation time. Constructors or factories validate data, normalize representations when needed, and only return valid instances. Subsequent behaviors produce a new value object rather than mutating the old state.

## After This Lesson

You will be able to:

- Explain what an invariant is and distinguish it from input validation or use-case policies.
- Design value objects that are valid from the moment of instantiation.
- Use constructors, static factories, and named factories appropriately.
- Apply immutability, value-based equality, and data normalization.
- Choose how to handle errors when creating value objects.
- Organize nested value objects, validate multi-attribute rules, and avoid primitive obsession.
- Persist, reconstitute, and test value objects without losing invariants.

## 1. Why Do Value Objects Need to Protect Validity?

Suppose a sales system uses `BigDecimal` to represent monetary amounts and `LocalDate` for start and end dates. Every usage site must perform checks itself:

```java
if (amount == null || currency == null) {
    throw new IllegalArgumentException();
}

if (endDate == null || startDate == null || !startDate.isBefore(endDate)) {
    throw new IllegalArgumentException();
}
```

If the same rule appears in controllers, services, background jobs, and listeners, different places may validate differently. A new code path might forget to check; another place might normalize data inconsistently.

A value object groups related data along with its intrinsic rules into a meaningful type:

```java
Money price;
DateRange promotionPeriod;
Quantity orderedQuantity;
```

Instead of passing around disconnected primitive values, the model clearly expresses the concept and the conditions that concept must satisfy. Once a caller has a `DateRange` instance, it can rely on the contract that the start and end dates have already been validated.

### Primitive Obsession

*Primitive obsession* is the tendency to overuse primitive data types such as `String`, `int`, `long`, or `BigDecimal` for concepts that have their own rules. For example, `String` may be used for postal codes, order codes, emails, and currency codes even though they have different meanings and constraints.

Not every primitive needs to be wrapped in a class. Create a value object when the concept has domain meaning, rules, operations, or comparison semantics important enough to express explicitly. A simple internal counter can remain an `int`.

## 2. What Is a Value Object Invariant?

An **invariant** is a condition that must always hold true for every valid instance throughout the object's lifetime. For an immutable value object, the condition is checked when the instance is created and cannot be violated by subsequent modifications.

Examples:

| Value object | Applicable invariant |
| --- | --- |
| `DateRange` | The start date must be before the end date if the interval uses the `[start, end)` convention. |
| `Money` | Amount and currency must not be null; precision must match the domain's currency rules. |
| `Quantity` | Value must be non-negative; unit of measure must be specified. |
| `Percentage` | Value must fall within the allowed range, such as 0 to 100 percent. |
| `EmailAddress` | Address must satisfy the formatting and normalization policy chosen by the system. |

Invariants must stem from business meaning, not from arbitrary technical assumptions. For example, you should not assume every `Money` must be non-negative if the accounting domain has negative adjustment entries. The condition "an order cannot have a negative total" may belong to `Order` or a specialized value object such as `NonNegativeAmount`, depending on the domain language.

### Intrinsic Invariants vs. External Rules

Not every condition related to a value object belongs inside the value object itself.

- **Intrinsic invariants:** require only the object's own constituent values to evaluate. For example, `DateRange` requires the start date to be before the end date.
- **Aggregate rules:** depend on state and relationships with other objects. For example, a confirmed order cannot have its shipping address changed.
- **Use-case policies:** depend on the actor, timing, permissions, or workflow configuration. For example, Gold-tier customers receive a discount during the current campaign.
- **System boundary checks:** depend on the protocol or external data. For example, whether a JSON date field has the right format.

A value object should protect the conditions that give that value itself meaning. Do not put every system policy into the constructor, especially if a rule depends on a database, the current user, or an external service.

## 3. Creating Valid Value Objects from the Start

A key principle is never to allow a half-valid instance to exist and hope the caller remembers to call `validate()` before using it. Object creation should serve as a clear validation boundary.

A typical flow:

```mermaid
flowchart TD
    A[Raw input from request, file, or database]
    B[Parse data types and formats]
    C[Constructor or factory checks invariants]
    D{Valid data?}
    E[Return Value Object]
    F[Return error or validation result]
    A --> B --> C --> D
    D -->|Yes| E
    D -->|No| F
```

For example, a request sends the date string `2026-12-01`. The presentation adapter can parse the string into a `LocalDate`. Then, the `DateRange` factory checks the relationship between the two dates. Parsing the string belongs to the communication boundary; whether two dates form a valid range belongs to the value object.

### Validating Constructor

For small value objects, a constructor is direct and easy to understand. In a Java record, the compact constructor allows validating and normalizing parameters before fields are assigned:

```java
public record DateRange(
    LocalDate startInclusive,
    LocalDate endExclusive
) {
    public DateRange {
        Objects.requireNonNull(startInclusive, "startInclusive");
        Objects.requireNonNull(endExclusive, "endExclusive");

        if (!startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException(
                "The start date must be before the end date"
            );
        }
    }

    public boolean contains(LocalDate date) {
        Objects.requireNonNull(date, "date");
        return !date.isBefore(startInclusive)
            && date.isBefore(endExclusive);
    }
}
```

Here the time interval uses the `[startInclusive, endExclusive)` convention: including the start date and excluding the end date. This convention allows adjacent ranges to be joined without overlapping on the boundary day. If the business uses a closed interval or another convention, it must be reflected clearly in the names and behavior.

When calling `new DateRange(...)`, an instance cannot exist with null dates or an empty/inverted range. The `contains` method also directly expresses the meaning of the date range.

### Static Factory and Named Factory

When a constructor cannot sufficiently express how an object is created or multiple creation rules are needed, use a static factory:

```java
public record Percentage(BigDecimal value) {
    public Percentage {
        Objects.requireNonNull(value, "value");
        value = value.stripTrailingZeros();

        if (value.signum() < 0 || value.compareTo(BigDecimal.valueOf(100)) > 0) {
            throw new IllegalArgumentException(
                "Percentage must be between 0 and 100"
            );
        }
    }

    public static Percentage zero() {
        return new Percentage(BigDecimal.ZERO);
    }

    public static Percentage ofPercent(String rawValue) {
        Objects.requireNonNull(rawValue, "rawValue");
        try {
            return new Percentage(new BigDecimal(rawValue));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Invalid percentage", ex);
        }
    }
}
```

`ofPercent` indicates that the input value is in percent units, avoiding confusion over whether `0.2` means 0.2% or 20%. `zero()` represents a commonly used special value. A factory is also an appropriate place to centralize complex creation logic or return a specific result type.

`BigDecimal.stripTrailingZeros()` normalizes `10.0` and `10.00` to the same representation before the record generates `equals` and `hashCode`. For zero, you can explicitly normalize to `BigDecimal.ZERO` if an absolutely consistent representation is desired.

### Private Constructor When Creation Control Is Needed

If you want to force callers to use a clearly named factory, you can use a regular class with a private constructor:

```java
public final class CustomerCode {
    private final String value;

    private CustomerCode(String value) {
        this.value = value;
    }

    public static CustomerCode of(String rawValue) {
        Objects.requireNonNull(rawValue, "rawValue");
        String normalized = rawValue.trim().toUpperCase(Locale.ROOT);

        if (!normalized.matches("CUS-[0-9]{6}")) {
            throw new IllegalArgumentException("Invalid customer code");
        }

        return new CustomerCode(normalized);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof CustomerCode code
            && value.equals(code.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
```

The uppercase rule and pattern in this example are only appropriate if the business confirms codes are case-insensitive and follow that structure. You must not normalize data based on a technical assumption if doing so alters the meaning or an already issued code.

## 4. Choosing Between Constructor, Factory, and Parse Method

There is no single creation style that fits every value object. Choose based on the intended meaning and error-handling approach.

| Creation Style | Suitable When | Example |
| --- | --- | --- |
| Public validating constructor | Small type, single natural way to construct, concise rules | `new DateRange(start, end)` |
| Static factory | Need expressive naming, multiple variants, or normalization | `Money.of(amount, currency)` |
| Named factory | Creation modes carry distinct semantics | `DateRange.ofInclusiveDates(...)`, `Percentage.ofPercent(...)` |
| Parse factory | Input is a string or external format | `CustomerCode.parse(raw)` |
| Result-returning factory | User input may fail frequently and caller wants typed error handling | `EmailAddress.tryCreate(raw)` returning `Result` or `Either` |

Do not create a separate factory class for every value object if it merely forwards to `new`. A factory is useful when it expresses meaningful creation policies, conversions, or error handling.

### Parsing and Validation Are Two Separate Concerns

Parsing converts raw data into a structured data type. Validation checks whether that value is valid according to the domain.

Examples:

- The string `2026-02-30` cannot be parsed into a `LocalDate`.
- Two dates parse successfully, but `start` after `end` forms an invalid `DateRange`.
- The string `"-5"` parses as a quantity, yet may be invalid inside an `OrderLine`.

Keeping these two steps distinct produces accurate error messages and prevents HTTP/JSON details from leaking into the domain model.

## 5. Immutability

Value objects should typically be immutable: once created, their constituent values do not change. If a new value is needed, create a new instance.

Example:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Cannot add different currencies"
            );
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

`add` returns a new `Money`; both input values remain unchanged. In a production example, the constructor would also apply precision and rounding policies appropriate for the currency and business domain.

### Why Is Immutability Useful?

- No need to worry about another place silently mutating the value after validation.
- Instances can be shared across multiple objects with low risk of side effects.
- Equality and hash codes remain stable throughout the lifetime.
- Easy to use in collections, caches, and concurrent processing.
- Each transforming method clearly expresses the new value produced.

### Records Do Not Guarantee Deep Immutability

A Java record has `final` fields, but if a field holds a mutable collection, the collection's contents can still be modified. Defensive copying is required:

```java
public record ProductTags(List<String> values) {
    public ProductTags {
        Objects.requireNonNull(values, "values");
        values = List.copyOf(values);
    }
}
```

`List.copyOf` creates a list that cannot be modified through the returned reference. If elements inside are also mutable, you still need to protect them or choose immutable element types. Likewise, do not return internal arrays or mutable objects that callers can modify.

## 6. Value-Based Equality

Two value objects are considered equal when their meaningful attributes are equal according to domain rules. They do not need a separate ID to distinguish them.

For example, two `DateRange` instances with the same start date and end date represent the same time period. Two `Money` instances with the same amount and currency represent the same monetary value.

With Java records, `equals` and `hashCode` are generated based on the components. With regular classes, both methods must be implemented consistently using the exact attributes that define the value.

### Be Careful with BigDecimal

`BigDecimal.equals` distinguishes scale: `new BigDecimal("10.0")` is not equal to `new BigDecimal("10.00")` under `equals`, even though `compareTo` considers them equal. Therefore, value objects containing `BigDecimal` need appropriate normalization or equality rules.

Several options:

- Normalize scale in the constructor according to the business unit.
- Use `stripTrailingZeros()` if scale carries no meaning.
- Implement equality based on `compareTo` if the domain treats different scales as the same value, while implementing a compatible `hashCode`.

For `Money`, scale may depend on the currency. If the business requires `10.0 USD` and `10.00 USD` to be equal, normalize to the chosen number of decimal places before equality is used.

### Do Not Use Identity for Value Objects

Do not add a UUID just to distinguish two identical `Money` or `DateRange` values. If a concept must be tracked individually over time, has a lifecycle, and needs to distinguish two instances with the same attributes, it may be an entity rather than a value object.

## 7. Data Normalization and Canonical Representation

Normalization turns representations considered equivalent into a single unified form. It makes equality, searching, persistence, and comparison more predictable.

Examples that can be normalized:

- Trimming leading/trailing whitespace on codes if whitespace carries no meaning.
- Converting case-insensitive codes to a canonical case.
- Standardizing the scale of monetary amounts by currency.
- Normalizing units of measure to a base unit if the domain defines conversions.
- Normalizing timestamps to a time-zone convention if the business treats them as the same instant.

Do not normalize blindly. People's names, addresses, partner codes, or emails may have specific rules. Lowercasing, stripping accents, dropping leading zeros, or converting time zones can lose information. If both the original value for display/auditing and the normalized value are needed, model the raw input and normalized value separately.

### Values and Units Must Travel Together

`100` does not tell you whether it is 100 VND, 100 USD, 100 kilograms, or 100 items. A value object should retain the unit or currency whenever they affect meaning.

For example, you cannot add `5 kg` to `3 pieces` just because both contain a number. Nor can you add `10 USD` to `10 EUR` without a conversion rule. Keeping the unit in the data type prevents errors right at the model's API.

## 8. Complete Examples: Money and Quantity

### Money

`Money` needs to keep both the amount and the currency. The constructor below checks for null and normalizes decimal places according to the ISO currency supported by Java:

```java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException(
                "Currency has no standard fraction digit definition"
            );
        }

        try {
            amount = amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Amount has more fractional digits than the currency allows",
                ex
            );
        }
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Currencies must match when adding money"
            );
        }
        return new Money(amount.add(other.amount), currency);
    }
}
```

`RoundingMode.UNNECESSARY` requires that no rounding is needed to bring the amount to the standard scale; if non-zero digits would have to be dropped, creation fails. This is a strict choice for illustration. A domain might need a factory that explicitly accepts a `RoundingMode` or a business-defined rounding policy. You should not silently round inside a constructor without the caller knowing.

`Currency.getDefaultFractionDigits()` is the default rule for currency codes in Java's library and does not completely replace the currency policies of every financial product. Some asset types, accounting units, or workflows have custom precision; in such cases, model the specific rules explicitly.

### Quantity

`Quantity` holds an amount together with a unit of measure. The simple example below allows non-negative values and only adds two quantities with the same unit:

```java
public record Quantity(BigDecimal amount, Unit unit) {
    public Quantity {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(unit, "unit");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        amount = amount.stripTrailingZeros();
    }

    public Quantity add(Quantity other) {
        Objects.requireNonNull(other, "other");
        if (unit != other.unit) {
            throw new IllegalArgumentException("Units must match");
        }
        return new Quantity(amount.add(other.amount), unit);
    }
}

public enum Unit {
    PIECE,
    KILOGRAM
}
```

`Quantity` allows 0 because that value can be useful in inventory or calculations. `OrderLine` can require a quantity greater than 0 because an ordered line item cannot have a quantity of 0. This is an example of placing invariants at the right level: general `Quantity` rules in the value object, and line-item-specific rules in the entity/aggregate.

## 9. Composing Multiple Value Objects to Represent a Concept

A value object can contain other value objects to avoid disconnected primitives. For example, an address can consist of separately modeled components:

```java
public record PostalCode(String value) {
    public PostalCode {
        Objects.requireNonNull(value, "value");
        value = value.trim();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Postal code is required");
        }
    }
}

public record Address(
    String street,
    String city,
    String countryCode,
    PostalCode postalCode
) {
    public Address {
        Objects.requireNonNull(street, "street");
        Objects.requireNonNull(city, "city");
        Objects.requireNonNull(countryCode, "countryCode");
        Objects.requireNonNull(postalCode, "postalCode");

        street = street.trim();
        city = city.trim();
        countryCode = countryCode.trim().toUpperCase(Locale.ROOT);

        if (street.isEmpty() || city.isEmpty() || countryCode.isEmpty()) {
            throw new IllegalArgumentException("Address fields are required");
        }
    }
}
```

This is only a minimal example. Real-world addresses differ in structure by country; postal codes may not exist or may follow country-specific formats. A good model should reflect the policies of the countries the system serves rather than applying one universal regex.

If a piece of data has its own rules and comparison semantics, it may deserve its own value object. If it is just a simple string with no independent meaning, keeping it as an attribute can be clearer.

## 10. Creating Value Objects from Untrusted Data

Data can arrive from HTTP requests, imported files, message brokers, legacy databases, or partner APIs. These sources do not automatically guarantee valid data.

A safe workflow typically includes:

1. **Parse at the boundary:** convert strings, numbers, and timestamps into appropriate data types; handle malformed formats.
2. **Intentional normalization:** apply confirmed rules for whitespace, letter casing, units, or precision.
3. **Create the value object:** constructor/factory checks intrinsic invariants.
4. **Execute domain behavior:** aggregate or domain service applies rules that depend on state and other relationships.
5. **Translate errors appropriately:** adapter presents errors to the user or records invalid integration data.

### Choosing How to Represent Errors

There are two common approaches:

- **Exception:** suitable when a constructor/factory cannot create a valid instance and the caller should abort the current flow. Use exceptions with clear messages; avoid returning null.
- **Result/Either/Validation:** suitable when input data may frequently be invalid and the application wants to collect multiple errors for display or handling. The result type should clearly represent success or a list of errors.

For example, a factory returning `Optional` can signal creation failure, but usually lacks sufficient information to explain the cause. If specific messages are needed, use a `Result<EmailAddress, ValidationError>` type or an equivalent structure.

You should not have an "invalid" value object with an `isValid=false` flag and rely on every caller to remember to check it. That defeats the primary benefit of the type: the mere existence of an instance should prove it has passed validation.

### Validating Across Layers Without Duplicating Rules

The presentation layer may check required fields for early feedback. The value object must still check its invariants because it can be constructed from many different entry points. The two checks serve different purposes: protocol validation provides friendly feedback; domain validation protects the model regardless of data source.

## 11. Value Objects in Entities and Aggregates

Value objects are typically components of an entity or aggregate. The entity owns the lifecycle; value objects describe the values the entity uses.

For example, `Order` can contain `Money total`, `Address deliveryAddress`, and a list of `OrderLine`s. When a customer changes the shipping address before the order is confirmed, the aggregate can replace the entire `Address` with a new value object after checking the order status.

```java
public final class Order {
    private Address deliveryAddress;
    private OrderStatus status;

    public void changeDeliveryAddress(Address newAddress) {
        Objects.requireNonNull(newAddress, "newAddress");
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Delivery address can only change while the order is a draft"
            );
        }
        this.deliveryAddress = newAddress;
    }
}
```

`Address` protects the intrinsic validity of the address itself. `Order` decides when the address is allowed to change. These are two different layers of rules and should be kept where they belong.

### Replacing a Value Object Instead of Mutating Attributes

With immutable value objects, changing part of a value usually creates a new instance:

```java
Address updatedAddress = new Address(
    "12 Nguyen Hue",
    "Ho Chi Minh City",
    "VN",
    new PostalCode("700000")
);

order.changeDeliveryAddress(updatedAddress);
```

The aggregate decides whether to accept the new value. If the change is accepted, it replaces the reference to the old value object with the new value object. Other places holding the old value are not unintentionally modified.

## 12. Persisting and Reconstituting Value Objects

A value object does not necessarily need its own table or primary key. How it is persisted depends on the domain structure and persistence technology:

- Store attributes as columns in the owning entity/aggregate's table.
- Use an embedded value or owned type if the ORM supports it.
- Store as JSON/document if appropriate for querying and data lifecycle.
- Use a separate table when that storage structure is needed, without thereby turning the value object into a domain entity.

What matters is that when reading data back, the system reconstitutes it via a constructor/factory or equivalent mechanism so invariants are checked. Do not let an ORM or deserializer instantiate an object bypassing validation and pass it straight into the domain.

### Persistence Mapping Does Not Determine Domain Nature

A value object can be stored across multiple columns; an entity can be stored in one table; one table can contain data for multiple concepts. Database structure does not decide which object is an entity or a value object. Its nature is determined by identity, meaning, lifecycle, and business rules.

If using JPA `@Embeddable`, inspect how the ORM instantiates, accesses fields, and handles nulls. You can use a mapper to build a validated domain value object from its persistence representation. For historical data that no longer satisfies current rules, use a migration or an intentional compatibility policy rather than silently bypassing invariants.

## 13. Testing Value Objects

Value objects are usually well suited for unit tests because they do not require a database, Spring context, or message broker.

Test categories to include:

- **Valid values:** constructor/factory creates instances for standard cases.
- **Valid boundaries:** minimum/maximum values, adjacent start/end dates, exact currency precision.
- **Invalid values:** null, empty strings, inverted date ranges, negative quantities, or unsupported currencies.
- **Equality:** two instances with the same value are equal; differing units or meaningful attributes are not equal.
- **Hash code:** equal instances must have equal hash codes.
- **Immutability:** operations return new values and do not alter old instances; mutating an input collection cannot alter internal contents.
- **Normalization:** representations considered equivalent by the domain are normalized consistently.
- **Operations:** adding money with different currencies is rejected; adding quantities with different units is rejected.

Example test for `DateRange`:

```java
class DateRangeTest {
    @Test
    void rejectsAnEmptyRange() {
        LocalDate day = LocalDate.of(2026, 12, 1);

        assertThrows(
            IllegalArgumentException.class,
            () -> new DateRange(day, day)
        );
    }

    @Test
    void includesStartAndExcludesEnd() {
        DateRange range = new DateRange(
            LocalDate.of(2026, 12, 1),
            LocalDate.of(2026, 12, 5)
        );

        assertTrue(range.contains(LocalDate.of(2026, 12, 1)));
        assertFalse(range.contains(LocalDate.of(2026, 12, 5)));
    }
}
```

Tests verify the type's contract. If date rules change, these tests help the team detect impacts everywhere `DateRange` is used.

## 14. Common Mistakes

- **Allowing invalid instances to exist:** creating the object first and requiring callers to remember to call `validate()`.
- **Using setters on value objects:** state can change after validation and equality/hash code can become unstable.
- **Using primitives despite clear domain meaning:** `BigDecimal` cannot prevent adding two different currencies on its own.
- **Wrapping every primitive in a class:** adding types with no meaning or rules, making the model heavier.
- **Putting all rules in the value object:** rules depending on aggregate state, actors, or campaign policies are misplaced.
- **Over-normalizing data:** erasing information or altering meaning by assuming similar-looking values are equivalent.
- **Forgetting units:** storing `amount` without currency or unit makes operations unsafe.
- **Ignoring `BigDecimal` equality:** `10.0` and `10.00` may not be equal under `equals` if not normalized.
- **Assuming records are always deeply immutable:** `final` fields do not stop mutable collections from being modified.
- **Letting ORMs bypass invariants:** persistence data is hydrated into domain objects without running validation.
- **Adding IDs to value objects:** adding an identifier when the object's meaning depends only on its value.
- **Silent rounding:** constructor alters monetary amounts without expressing the business's rounding policy.

## 15. Process for Designing a Value Object

When you notice a group of primitives representing a domain concept, follow these steps:

1. **Name the concept:** what term do domain experts use and what does it mean?
2. **Identify attributes:** which values constitute the concept and which units affect meaning?
3. **Write invariants:** which conditions must hold for every valid instance?
4. **Separate rules:** which conditions belong to the value object, aggregate, application, or communication boundary?
5. **Choose creation mechanism:** constructor, static factory, named factory, or result-returning factory.
6. **Decide normalization:** which values are equivalent and need a canonical representation? Does the original value need to be kept?
7. **Design equality:** which attributes determine whether two instances are equal?
8. **Preserve immutability:** use final fields, provide no setters, and defensively copy mutable collections.
9. **Define operations:** provide only meaningful operations and validate unit/value compatibility.
10. **Design persistence:** ensure reconstitution goes through valid creation paths and avoid leaking ORM details into the domain.
11. **Write tests:** verify normal cases, boundary cases, failure cases, equality, hash code, and immutability.

## Review Checklist

- [ ] The value object is named in the domain language.
- [ ] It is identified by value rather than by a separate identifier.
- [ ] Required attributes and units are clear.
- [ ] Intrinsic invariants are checked upon creation.
- [ ] No half-valid state or `isValid` flag requiring manual checks exists.
- [ ] Constructors/factories do not depend on a database, HTTP, or framework.
- [ ] Values are normalized according to justified rules.
- [ ] Equality and hash code are consistent with domain meaning.
- [ ] No setters or mutable references can alter the instance.
- [ ] Operations validate units, currencies, and precision.
- [ ] Aggregates own rules that depend on state and relationships outside the value object.
- [ ] Persistence/deserialization reconstitutes objects through validation.
- [ ] Unit tests cover valid, invalid, and boundary cases.

## Conclusion

Value objects help model concepts defined by value and bundle data together with invariants into a meaningful type. When constructors or factories only produce valid instances, objects are immutable, and equality reflects true semantics, consuming classes can rely on a clear contract. Keep intrinsic invariants inside the value object, place state-dependent rules in aggregates or the application layer, and ensure every data reconstitution path respects the same conditions. This approach makes the domain model safer, easier to test, and more accurate in expressing the business.
