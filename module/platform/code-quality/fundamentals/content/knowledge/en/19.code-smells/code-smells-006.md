# Using Primitives Instead of Domain Concepts That Need Constraints

In the `CODE_QUALITY_FUNDAMENTALS` module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Code Smells** chapter, a common design signal is using overly generic data types such as `int`, `long`, `String`, `BigDecimal`, or `Map<String, Object>` to represent **business concepts with specific meanings and constraints**. This smell is commonly called **Primitive Obsession** — *overusing primitives or overly generic value types*.

Notably, `String` and `BigDecimal` are **not Java language primitive types**. Yet in the context of code smells, they can still act as "raw data containers" when the program needs a **domain type** with a concrete contract. The problem is not using `int` or `String` itself, but that **business meaning, units of measurement, and validity rules exist only in the developer's memory**, rather than being expressed at data boundaries.

For example, a method taking:

```java
BigDecimal calculateTotal(
        String customerId,
        String productId,
        int quantity,
        BigDecimal unitPrice,
        String currencyCode,
        BigDecimal discountRate);
```

The signature reveals *Java types*, yet does not guarantee:

- `customerId` and `productId` are not accidentally swapped since both are `String`.
- `quantity` must be greater than 0.
- `unitPrice` is non-negative and has decimal places matching the currency.
- `currencyCode` is a unit supported by the system, such as VND or USD.
- `discountRate` represents a fraction `0.20` or a percentage `20`; whether it lies within allowed bounds.

A call can **compile successfully** despite wrong semantics, such as swapping two string IDs, passing a negative quantity, or passing discount `20` to code expecting a ratio from 0 to 1. Checks for those rules end up repeated after every call, and a single path forgetting a check can cause a bug.

**Lesson goal:** recognize when raw data is hiding a domain concept, decide whether to create a dedicated value type, implement invariants in Java, and evaluate the fix across correctness, readability, and maintenance cost.

After this lesson, you can:

- Distinguish primitive obsession from sensible use of basic types.
- Identify **units**, **value domain**, **format**, **comparison rules**, and **valid operations** of a business concept.
- Use Java `record` or immutable value classes to enforce invariants right at construction.
- Design types like `CustomerId`, `ProductId`, `Quantity`, `Money`, and `DiscountRate` to prevent data mix-ups.
- Place data conversions from JSON/DB at appropriate boundaries while keeping clear error messages.
- Refactor incrementally and test both legacy behavior and invalid inputs.

## 1. Recognizing Primitive Obsession

An overly broad data type "permits" many values that the business domain **forbids**. For instance, `int` allows zero and negative numbers, whereas **purchase quantity** must be a positive integer. `BigDecimal` can be negative, whereas **selling unit price** normally cannot. `String` can be blank or arbitrary text, whereas **order code** has its own format and semantics.

### Common Signs

| Sign in Code | Real Risk | Questions to Ask |
| --- | --- | --- |
| Multiple parameters typed `String` or `long` | Swapping IDs without compiler error | Which domain entity does each value represent? |
| `quantity > 0` checks scattered across controller, service, repository | One path forgets validation or checks inconsistently | Is there a boundary producing a "valid quantity"? |
| `price.multiply(rate)` expressions in many places | Wrong unit, rounding, or currency | Which domain concept owns this operation? |
| `String status` compared against many handwritten literals | Typos, missed states, illegal transitions | Can an enum and transition model be used? |
| `Map<String, Object>` used for domain data | Dynamic casts, missing keys, runtime-only errors | Is there a stable data structure/contract? |
| Names `value`, `amount`, `number` without units | Confusing dong with cents, seconds with milliseconds, 0.2 with 20% | Where do unit and conversion policy live? |
| A group of fields always passed together | Related fields easily separated or updated out of sync | Could that group be one domain value? |

**Do not conclude from parameter count alone.** An internal math function taking two `double`s can be completely clear. The smell appears strongly when values with **different domain contracts** share the same representation, or when right behavior relies on unprotected rules.

### Domain Concepts Differ from Storage Types

Examples:

| Concept | Common Storage Type | Constraints/Semantics to Consider |
| --- | --- | --- |
| Purchase quantity `Quantity` | `int` | Greater than 0; is there a business upper limit? |
| Available points `AvailablePoints` | `long` | Non-negative; updates must protect concurrency invariants |
| Product ID `ProductId` | `String` or `UUID` | Non-blank, valid format, cannot swap with `CustomerId` |
| Money `Money` | `BigDecimal` + currency | Currency unit, decimal digits, rounding, addition rules |
| Discount rate `DiscountRate` | `BigDecimal` | Value from 0 to 1; distinct from percent 0 to 100 |
| Delivery date `DeliveryDate` | `LocalDate` | Applicable timezone/region and whether date is permitted by rules |
| Email address `EmailAddress` | `String` | Suitable syntax rules; not synonymous with verified ownership |
| Order status `OrderStatus` | `String` | List of valid states and transitions |

Note: "could create a dedicated type" **does not mean doing so for everything**. A delivery date may be clear enough as `LocalDate` if boundary contracts guard it well. The goal is picking the right types and boundaries to **prevent likely bugs**, not maximizing class count.

## 2. Consequence: Valid Data Type Yet Wrong Domain Value

Look at this simple calculation method:

```java
import java.math.BigDecimal;

final class UnsafePricing {
    BigDecimal total(
            BigDecimal unitPrice,
            int quantity,
            BigDecimal discountRate) {
        BigDecimal subtotal =
                unitPrice.multiply(BigDecimal.valueOf(quantity));
        return subtotal.multiply(BigDecimal.ONE.subtract(discountRate));
    }
}
```

Java accepts calls such as:

```java
UnsafePricing pricing = new UnsafePricing();

pricing.total(new BigDecimal("100000"), -2, new BigDecimal("0.10"));
pricing.total(new BigDecimal("100000"),  2, new BigDecimal("10"));
pricing.total(new BigDecimal("-100000"), 2, new BigDecimal("0.10"));
```

Those calls have **valid Java types**, yet violate the illustrative contract "non-negative unit price, positive quantity, discount rate from 0 to 1". Results can become negative or nonsensical. If code across layers patches over this with `Math.max`, `abs()`, or defaulting discount to 0, the system may mask invalid input instead of reporting the real cause.

### The Compiler Protects Types, Not Business Rules Automatically

`int` guarantees a 32-bit integer, not `quantity > 0`. `BigDecimal` guarantees decimal representation, not whether it is money, which currency, or how to round. `String` guarantees character sequences, not distinguishing product IDs from customer IDs.

Therefore two contract layers need protection:

1. **Structural contract:** right Java types, right data shape.
2. **Domain contract:** permitted values, units, and transformations under business rules.

Creating domain types moves part of the domain contract out of comments or reminders into **a readable, checked API**, though it does not eliminate all tests or all risks by itself.

## 3. Value Object: Expressing Concepts via Values and Immutability

A **Value Object** is an object identified by its **value** rather than an independent entity lifecycle. Two `Money` objects with the same amount and currency can be considered equal by value. Conversely, two `Customer`s with the same name are not necessarily the same entity; they have separate IDs and lifecycles.

In modern Java, `record` suits many value objects because:

- Components are declared explicitly.
- Constructor, accessors, `equals`, `hashCode`, and `toString` follow the components.
- Component fields are `final`, with no default setters.
- **Validation and normalization** can live in a compact constructor.

However, `record` guarantees only **shallow immutability**. If a record holds a mutable `List`, array, or another mutable object, data inside can still change through references. Use immutable components or defensive copying appropriately.

### Example 1: Strongly Typed Identifiers

```java
import java.util.Objects;
import java.util.UUID;

record CustomerId(UUID value) {
    CustomerId {
        Objects.requireNonNull(value, "customer id");
    }

    static CustomerId parse(String raw) {
        return new CustomerId(UUID.fromString(raw));
    }
}

record ProductId(UUID value) {
    ProductId {
        Objects.requireNonNull(value, "product id");
    }

    static ProductId parse(String raw) {
        return new ProductId(UUID.fromString(raw));
    }
}

final class PurchaseLookup {
    void reserveFor(CustomerId customerId, ProductId productId) {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(productId);
        // Look up and apply related business rules.
    }
}
```

With this API, the compiler **forbids** passing `ProductId` in place of `CustomerId`:

```java
CustomerId customer =
        new CustomerId(UUID.fromString("123e4567-e89b-12d3-a456-426614174000"));
ProductId product =
        new ProductId(UUID.fromString("123e4567-e89b-12d3-a456-426614174001"));

PurchaseLookup lookup = new PurchaseLookup();
lookup.reserveFor(customer, product); // Valid

// lookup.reserveFor(product, customer);
// Does not compile: ProductId cannot be used in place of CustomerId.
```

This is a major advantage: parameter-swapping bugs **are stopped at compile time** rather than discovered only via tests or production data. Even though both ultimately store `UUID` in the DB, they represent two different concepts in the business domain.

**Limitation:** `CustomerId` can verify UUID format and prevent ID-type mix-ups, yet does not prove that the ID exists in the DB or that the caller has permission to access that customer. Conditions depending on external state still must be checked at the appropriate business boundary.

### Example 2: Quantity Accepting Only Positive Values

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }
    }

    Quantity plus(Quantity other) {
        return new Quantity(Math.addExact(value, other.value()));
    }
}
```

`new Quantity(0)` and `new Quantity(-5)` are rejected **right upon creation**. The `plus` method uses `Math.addExact` so `int` cannot silently overflow into a wrong value. Callers do not need to repeat `if (quantity <= 0)` at every step if data always passes through `Quantity`'s constructor.

Do not attach every business check to `Quantity`. For instance, **whether ordered quantity exceeds current inventory** depends on inventory state and the ongoing transaction; it must be checked in the ordering operation, not guaranteed merely by creating a `Quantity` object.

### Example 3: Discount Rate with Clear Semantics

```java
import java.math.BigDecimal;
import java.util.Objects;

record DiscountRate(BigDecimal fraction) {
    DiscountRate {
        Objects.requireNonNull(fraction, "discount rate");
        if (fraction.compareTo(BigDecimal.ZERO) < 0
                || fraction.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                    "Discount fraction must be in [0, 1]");
        }
        fraction = fraction.stripTrailingZeros();
    }

    static DiscountRate fromPercent(BigDecimal percent) {
        Objects.requireNonNull(percent, "percent");
        return new DiscountRate(
                percent.movePointLeft(2));
    }
}
```

Now the API distinguishes **fraction** from **percent input**:

```java
DiscountRate rate1 =
        new DiscountRate(new BigDecimal("0.20")); // 20%
DiscountRate rate2 =
        DiscountRate.fromPercent(new BigDecimal("20")); // 20%

// new DiscountRate(new BigDecimal("20"));
// Throws IllegalArgumentException: does not silently interpret 20 as 20%.
```

`fromPercent` makes unit conversion **explicit**. Normalizing with `stripTrailingZeros` gives values like `0.20` and `0.2` consistent arithmetic representation for record equality; range comparison still uses `compareTo`. If the system must preserve exact input digit count for display, separate display metadata from the normalized value rather than reconstructing input formatting from `DiscountRate`.

## 4. Money Is a Classic Example: A Number Alone Does Not Define Value

A `new BigDecimal("100")` by itself does not say whether it is 100 VND, 100 USD, 100 cents, or reward points. If the system passes `amount` and `currencyCode` as two loose parameters, developers can accidentally add different currencies. With discount rates, taxes, refunds, and rounding, proper representation matters even more.

### Designing a Unit-Aware `Money` Type

The illustrative example below adopts these rules:

- Use `BigDecimal`, **do not** represent money with `double` or `float`.
- Store both `amount` and `Currency` in one object.
- Normalize `scale` to the currency's standard decimal places via `Currency.getDefaultFractionDigits()`.
- **Do not silently round on construction**: a number lacking an exact representation in the chosen currency is rejected.
- Only add two amounts of **the same currency**.
- `Money` allows negative amounts because refunds and balance adjustments sometimes need them; specifically, **unit selling price** must be non-negative.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                    "Currency has no supported fraction digits");
        }
        amount = amount.setScale(digits, RoundingMode.UNNECESSARY);
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                    "Cannot add different currencies");
        }
        return new Money(amount.add(other.amount()), currency);
    }
}

record UnitPrice(Money value) {
    UnitPrice {
        Objects.requireNonNull(value, "unit price");
        if (value.amount().signum() < 0) {
            throw new IllegalArgumentException(
                    "Unit price cannot be negative");
        }
    }

    Money discountedLineTotal(Quantity quantity, DiscountRate rate) {
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(rate, "discount rate");

        BigDecimal subtotal = value.amount()
                .multiply(BigDecimal.valueOf(quantity.value()));
        BigDecimal discounted = subtotal
                .multiply(BigDecimal.ONE.subtract(rate.fraction()))
                .setScale(
                        value.currency().getDefaultFractionDigits(),
                        RoundingMode.HALF_UP);
        return new Money(discounted, value.currency());
    }
}
```

Some example calls:

```java
Currency vnd = Currency.getInstance("VND");
Currency usd = Currency.getInstance("USD");

UnitPrice price = new UnitPrice(
        new Money(new BigDecimal("100000"), vnd));
Money lineTotal = price.discountedLineTotal(
        new Quantity(2),
        DiscountRate.fromPercent(new BigDecimal("20")));
// lineTotal = Money(160000 VND).

Money oneDollar = new Money(new BigDecimal("1.00"), usd);
Money tenThousandDong =
        new Money(new BigDecimal("10000"), vnd);
// oneDollar.plus(tenThousandDong) throws IllegalArgumentException.

// new UnitPrice(new Money(new BigDecimal("-1"), vnd));
// Throws IllegalArgumentException: no negative unit price.
```

This snippet illustrates **one rounding policy**: rounding `HALF_UP` after computing the discounted line total. In real business domains, rounding might apply per unit item, per tax bracket, or per financial regulations. The difference between "round per line" and "round on order total" can change money amounts. The policy must be confirmed, named, documented, and tested — never assume `HALF_UP` is universal.

**Model boundary:** `Currency.getDefaultFractionDigits()` reflects JDK currency digit conventions, and does not cover every payment provider requirement or cash rounding regulation. Some payment APIs accept **smallest currency units** as integers; adapters must convert with validation rather than blindly passing raw `BigDecimal` values without confirming units.

### Why Separate `Money` and `UnitPrice`?

`Money` protects the relationship between amount and currency; negative amounts still make sense for an **adjustment**. `UnitPrice` is a narrower concept adding the "non-negative" invariant. Putting `amount >= 0` into `Money` could force the system to invent another type or use `abs()` tricks to represent legitimate negative adjustments.

From this follows a principle: **do not cram every contextual constraint into a general value type**. Distinguish invariants intrinsic to the value itself from rules that hold only in **one usage context**.

For example, two `Money` values of the same currency can be added. Yet transferring money between two accounts still requires checking balance, permissions, idempotency, and concurrent transactions. A well-typed `Money` **does not by itself make money transfers safe**.

## 5. Where Should Invariants Live?

When seeing multiple checks on the same data, classify them before moving everything into a constructor.

| Constraint Type | Example | Suitable Place to Enforce |
| --- | --- | --- |
| **Intrinsic validity of a value** | `Quantity > 0`, `DiscountRate` from 0 to 1 | Value object constructor/factory |
| **Relationship among components of one value** | `Money` has amount and currency; period has `start < end` | Constructor of the composite value object |
| **Rules depending on other objects** | Purchase quantity does not exceed remaining stock | Ordering business logic, at shared data source with proper concurrency |
| **Time-dependent rules** | Coupon code has not expired | Business logic using explicitly provided time, with boundary tests |
| **Authorization rules** | Whether caller can view that customer | Authentication/authorization boundary of the operation |
| **Lifecycle state rules** | Paid order cannot return to draft | Entity/aggregate or domain service owning state transitions |
| **External verification rules** | Email actually belongs to the user | Email verification workflow, cannot be guaranteed by regex alone |

A good value object makes **internally invalid states hard or impossible to create**, yet does not replace transactional checks when information depends on other systems or changes over time.

### Domain Types Can Have Different Validity Levels

Email address example:

1. Input `String` from JSON may be empty, malformed, or whitespace only.
2. `EmailAddress` can represent syntax accepted by the application.
3. `VerifiedEmailAddress` or a verification status on the profile can indicate completed ownership verification.

Do not name a type `VerifiedEmailAddress` merely because a string matches a regular expression. Valid syntax **does not prove a mailbox exists or the user controls it**. Also, real-world email rules are complex; a simple handwritten regex cannot replace integration testing and appropriate acceptance policies.

A simple domain example using a compact constructor:

```java
import java.util.Objects;

record EmailAddress(String value) {
    EmailAddress {
        Objects.requireNonNull(value, "email");
        value = value.strip();
        if (value.isEmpty()
                || value.chars().anyMatch(Character::isWhitespace)
                || value.indexOf('@') <= 0
                || value.indexOf('@') == value.length() - 1) {
            throw new IllegalArgumentException(
                    "Email must satisfy application format");
        }
    }
}
```

This is a **minimal syntax check to illustrate the boundary**, not a full standards-compliant email validator. Rules on internationalized addresses, special domains, quoted characters, or normalization must be decided by the application. In particular, do not automatically lowercase the entire email without a matching contract: the local-part may be case-sensitive depending on receiving systems.

### A Well-Typed Status Does Not Automatically Enforce Valid Transitions

Replacing `String orderStatus` with `enum OrderStatus { DRAFT, CONFIRMED, PAID, CANCELLED }` eliminates typos in status names. Yet if the object exposes a setter allowing direct transitions from `CANCELLED` to `PAID`, the program can still violate lifecycle rules.

A solution is having the entity/aggregate expose named operations like `confirm()`, `markPaid()`, `cancel()` that verify preconditions before changing state. **Status type** protects the value set; **transition behavior** protects relationships between values over time.

## 6. Value Objects Need Genuine Immutability

Java `record` is convenient, yet does not automatically protect mutable elements:

```java
import java.util.List;

// Unsafe: callers can mutate the list contents externally.
record UnsafeTags(List<String> values) {}

// Better for a list of immutable Strings:
record ProductTags(List<String> values) {
    ProductTags {
        values = List.copyOf(values);
    }
}
```

`List.copyOf` creates an unmodifiable list that rejects `null` elements. Since the elements here are immutable `String`s, `ProductTags` prevents callers from mutating data after creation. If a list holds **mutable objects**, `List.copyOf` alone is still a shallow copy; deep-copy policies or converting elements to immutable types are needed.

Before using a value object as a `HashMap` key or `HashSet` element, make sure the components contributing to `equals`/`hashCode` cannot mutate during the key's lifetime. If inner values change after insertion, lookups become unpredictable.

### Decisions About Equality and Normalization

`record` generates component-based `equals`, so:

- `new Money(new BigDecimal("1.00"), USD)` and `new Money(new BigDecimal("1.0"), USD)` are equal in section 4's design because the constructor normalizes both to `scale=2`.
- Two `Money` values with the same `amount` yet different `currency` **are not equal**.
- `CustomerId` and `ProductId`, even holding the same UUID, are two **distinct types**, and cannot be treated as the same kind of domain identifier.
- Two email addresses differing only in letter case are treated as distinct in the illustrative `EmailAddress` type, since we **did not** normalize case; changing equality behavior must rest on an explicit contract.

**Normalization is not harmless.** Arbitrarily trimming, lowercasing, shifting timezones, or rounding can alter data meaning. Normalize only when explicitly specified. If the system must preserve original input for auditing or displaying exactly what the user typed, store *raw input* at the appropriate boundary separately from the *validated domain value* inside.

## 7. Place Data Conversion at API and Storage Boundaries

When an API receives JSON, many values start out as strings or numbers. When reading a DB row, a money column may return `DECIMAL` and currency code `VARCHAR`. This **does not force** every layer of the program to keep passing raw data.

A sensible boundary:

```mermaid
flowchart LR
    A["JSON / HTTP request<br/>String, number"] --> B["Input DTO"]
    B --> C["Parse + validate<br/>Mapper at boundary"]
    C --> D["Domain command<br/>CustomerId, ProductId,<br/>Quantity, Money, DiscountRate"]
    D --> E["Business service"]
    E --> F["Repository / adapter"]
    F --> G[("DB columns / External API")]
```

**DTO (Data Transfer Object)** serves external communication; **domain value objects** serve internal contracts. The classes can differ without being wasteful duplication: DTOs match JSON shape, while domain types stop invalid values from entering deep into the system.

### Java Example: Mapping Input Data Into a Domain Command

Suppose an API receives order info with strings for IDs, money, and discount percentage:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;
import java.util.UUID;

record CreateOrderRequest(
        String customerId,
        String productId,
        int quantity,
        String unitPrice,
        String currencyCode,
        String discountPercent) {}

record CreateOrderCommand(
        CustomerId customerId,
        ProductId productId,
        Quantity quantity,
        UnitPrice unitPrice,
        DiscountRate discountRate) {
    CreateOrderCommand {
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(productId);
        Objects.requireNonNull(quantity);
        Objects.requireNonNull(unitPrice);
        Objects.requireNonNull(discountRate);
    }
}

final class CreateOrderMapper {
    static CreateOrderCommand toDomain(CreateOrderRequest request) {
        Objects.requireNonNull(request, "request");
        return new CreateOrderCommand(
                new CustomerId(UUID.fromString(request.customerId())),
                new ProductId(UUID.fromString(request.productId())),
                new Quantity(request.quantity()),
                new UnitPrice(new Money(
                        new BigDecimal(request.unitPrice()),
                        Currency.getInstance(request.currencyCode()))),
                DiscountRate.fromPercent(
                        new BigDecimal(request.discountPercent())));
    }
}
```

The example intentionally keeps the mapper simple to show **the moment of conversion**. Invalid or missing data can throw `IllegalArgumentException`, `NumberFormatException`, `NullPointerException`, or `ArithmeticException`; in a real API, the request layer must **translate these into structured validation errors**, identifying which field needs fixing instead of exposing raw technical exceptions to users.

Once a valid `CreateOrderCommand` exists, inner code can rely on the local invariants of `Quantity`, `DiscountRate`, `Money`, and `UnitPrice`. It still must check **changing state conditions**: whether the product exists, whether the user has permission to buy, whether current price applies to the order, whether inventory suffices, and whether concurrent transactions are controlled.

### Do Not Force Domain Value Shapes as the Default JSON Format

For published APIs, you may need to preserve the existing format:

```json
{
  "customerId": "123e4567-e89b-12d3-a456-426614174000",
  "productId": "123e4567-e89b-12d3-a456-426614174001",
  "quantity": 2,
  "unitPrice": "100000",
  "currencyCode": "VND",
  "discountPercent": "20"
}
```

Do not assume changing a `String` parameter to `CustomerId` in Java requires changing JSON, OpenAPI schemas, DB schemas, and client apps. You can keep the external contract unchanged while **typing values right upon entering the business domain**. If intentionally changing the API, manage compatibility and public documentation separately.

With JPA/ORM, custom value types may require `AttributeConverter`, custom mappings, or multi-column embeddables. A `Money` record with two components does not automatically map to a single DECIMAL column. Decide explicitly: is money stored as `amount` and `currency` columns, or another convention; reading data back must also reconstruct objects through invariant-checking boundaries.

**Legacy data may be invalid.** When applying domain types to an existing database, inspect existing records and plan how to handle invalid rows, such as zero quantities or unknown currency codes. Do not turn on new constraints on every read path and suddenly prevent production from reading historical orders.

## 8. Testing Value Objects and Integration Points

A value object is useful because its invariants **can be tested independently**, while business operations using those invariants must also have appropriate tests.

### JUnit 5 Test Example

The tests below use the types presented in earlier sections:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class DomainValueTest {
    private static final Currency VND = Currency.getInstance("VND");
    private static final Currency USD = Currency.getInstance("USD");

    @Test
    void quantityMustBePositive() {
        assertThrows(IllegalArgumentException.class,
                () -> new Quantity(0));
        assertThrows(IllegalArgumentException.class,
                () -> new Quantity(-2));
        assertEquals(3, new Quantity(1).plus(new Quantity(2)).value());
    }

    @Test
    void quantityAdditionDoesNotSilentlyOverflow() {
        assertThrows(ArithmeticException.class,
                () -> new Quantity(Integer.MAX_VALUE)
                        .plus(new Quantity(1)));
    }

    @Test
    void discountMakesPercentConversionExplicit() {
        DiscountRate a = new DiscountRate(new BigDecimal("0.20"));
        DiscountRate b =
                DiscountRate.fromPercent(new BigDecimal("20"));
        assertEquals(a, b);

        assertThrows(IllegalArgumentException.class,
                () -> new DiscountRate(new BigDecimal("20")));
        assertThrows(IllegalArgumentException.class,
                () -> new DiscountRate(new BigDecimal("-0.01")));
    }

    @Test
    void moneyNormalizesScaleAndRejectsMixedCurrency() {
        Money first = new Money(new BigDecimal("1.0"), USD);
        Money second = new Money(new BigDecimal("1.00"), USD);
        assertEquals(first, second);

        assertThrows(IllegalArgumentException.class,
                () -> first.plus(new Money(
                        new BigDecimal("1"), VND)));
        assertThrows(ArithmeticException.class,
                () -> new Money(new BigDecimal("1.234"), USD));
    }

    @Test
    void unitPriceCannotBeNegative() {
        assertThrows(IllegalArgumentException.class,
                () -> new UnitPrice(
                        new Money(new BigDecimal("-1"), VND)));
    }

    @Test
    void lineTotalUsesTheDefinedRoundingPolicy() {
        UnitPrice unitPrice = new UnitPrice(
                new Money(new BigDecimal("100000"), VND));
        Money result = unitPrice.discountedLineTotal(
                new Quantity(2),
                DiscountRate.fromPercent(new BigDecimal("20")));

        assertEquals(
                new Money(new BigDecimal("160000"), VND),
                result);
    }
}
```

These test cases intentionally cover:

- **Valid values**, including positive quantities and valid rates.
- **Boundary values**: zero, negative, maximum limit, rate greater than 1.
- **Normalization rules**: 1.0 USD and 1.00 USD become value-equal objects.
- **Unit errors**: cannot add USD and VND.
- **Overflow**: addition does not silently produce wrong quantities.
- **Calculation behavior**: final result reflects the chosen rate and rounding policy.

Many more cases remain if the domain has taxes, fees, refunds, maximum discount caps, or per-line discount allocation. No small suite proves every combination of data is correct.

### Testing What the Compiler Already Guards with Types

A normal runtime unit test cannot directly invoke `reserveFor(productId, customerId)` to prove the type mismatch, because that code **does not compile**. You can document it or use compile-time testing mechanisms if the project needs compiler-level API verification. That is the difference between **type-system guarantees** and **runtime assertion evidence**.

Typing also does not prove concurrency handling is right. When two requests place orders concurrently, you still must verify inventory update boundaries or DB transactions, confirmed order counts, and deduplication mechanisms. `Quantity` only protects the meaning and range of a single value.

### Testing Boundary Conversion Contracts

Test mappers and API adapters for cases such as:

| Input Data | Boundary Expectation |
| --- | --- |
| ID not in valid UUID format | Return field-named validation error without invoking deep domain logic |
| `quantity=0` or negative | Do not construct `Quantity`; respond with invalid-input error |
| `unitPrice="-1"` | Reject if this is a selling unit price |
| Unsupported `currencyCode` | Do not construct `Money` for domain use |
| `unitPrice="1.234"` with USD | Report inability to represent exactly under scale policy |
| `discountPercent="20"` | Explicitly convert to fraction `0.2` |
| `discountPercent="200"` | Reject, do not silently treat as 200% or 2% |
| Missing required field | Clear input error; do not return public stack trace |

Distinguish **mapper tests** from **JSON/HTTP integration tests**: the mapper may behave accurately while the JSON decoder parses numbers improperly, drops fields, or inserts misleading defaults. Verify contracts at real request ingestion points when risk warrants.

## 9. Refactoring From Raw Data to Domain Types Without Breaking Contracts

Turning a `String` parameter into a value object looks simple, yet in a running system it can affect APIs, JSON, databases, ORMs, logs, shared libraries, and callers. A small, evidence-backed process is usually safer than an all-at-once switch.

### Step 1 — Identify the Symptom and Bugs to Prevent

Do not start with "let's create `Money` because a book says so." Look for concrete evidence:

- Past bugs mixing up `customerId` with `productId`.
- Multiple layers checking `quantity > 0` inconsistently.
- Most pricing bugs stemming from mixing up `0.2` with `20` or rounding differences.
- Mixed-currency additions occurring in a critical flow.
- Related fields routinely missing one element or updated out of sync.

If there is no clear risk, check whether a dedicated type genuinely improves expressiveness or merely adds a wrapping layer.

### Step 2 — Lock Down the Domain Contract

Before writing records, answer:

| Question | Example for `UnitPrice` |
| --- | --- |
| Which values are valid? | Valid currency, non-negative amount |
| What are the units? | VND and USD have different scale rules |
| Is normalization allowed? | Normalize scale if exact, no hidden rounding |
| Which operations are valid? | Multiply quantity, apply discount per confirmed rule |
| When must errors be raised? | Negative price, missing currency, more decimals than unit permits |
| Is external state involved? | Current price from catalog is not an intrinsic invariant of `UnitPrice` |

This is also when to choose **data boundaries**: JSON parsing, DB mapping, business condition checks, and calculations must sit with their rightful owners.

### Step 3 — Add Behavioral Characterization Tests Before Changing

For existing code, record cases the system currently handles properly, boundary values, and behaviors suspected to be bugs. For instance:

- Unit price 100,000 VND, quantity 2, 20% discount yields 160,000 VND.
- Quantity 0 must be rejected without creating an order.
- Do not add USD and VND without an explicit currency conversion step.
- If the API accepts percent 20, convert it to fraction 0.2 before computing.

If old code currently accepts invalid data, separate **behavior-preserving refactoring** from **intentional bug fixing**. Do not silently change external contracts and call it a pure refactoring.

### Step 4 — Create Small Types and Convert at One Boundary

Start with the concept delivering the clearest value, such as `Quantity` or `DiscountRate`. Keep external DTOs and JSON unchanged, converting to domain types at the ingestion point. Deeper layers pass value objects instead of continuing to pass raw numbers.

If many callers exist, temporarily maintain an adapter:

```java
import java.math.BigDecimal;

final class PricingFacade {
    // Temporary API accepting raw data from legacy callers.
    BigDecimal totalForLegacyCaller(
            BigDecimal unitAmount,
            int rawQuantity,
            BigDecimal rawDiscountFraction) {
        UnitPrice price = new UnitPrice(
                new Money(unitAmount,
                        java.util.Currency.getInstance("VND")));
        Quantity quantity = new Quantity(rawQuantity);
        DiscountRate discount = new DiscountRate(rawDiscountFraction);
        return price.discountedLineTotal(quantity, discount).amount();
    }
}
```

This adapter illustrates isolating **a well-defined legacy contract**; it assumes all legacy callers truly use VND and fractions from 0 to 1. If legacy data sometimes sends percent 20 or multiple currencies, do not hardcode VND and silently reinterpret values. Before introducing an adapter, verify the legacy contract and existing entry paths.

### Step 5 — Gradually Migrate Callers and Remove Redundant Checks

Once a path uses domain types, migrate remaining calls in small scopes and run tests each time. You can remove checks now enforced by value objects while keeping checks depending on live state, permissions, or transactions.

Do not force every layer to immediately call `quantity.value()` and pass `int` to the next layer: that reduces the domain type to a surface shell while losing API safety across boundaries. However, unwrapping primitives for SQL, serializers, or third-party library algorithms at **adapter boundaries** is normal.

### Step 6 — Measure Benefits and Trade-offs

After the fix, evaluate:

- Are ID mix-ups or unit errors rejected early by compiler/constructors?
- Are validation rules centralized and easier to test?
- Do business methods express meaning more accurately?
- Did unnecessary classes, roundabout conversions, or framework coupling creep in?
- Do APIs/DB/JSON preserve published contracts?
- Is invalid historical data handled by a proper strategy?

Concluding "refactoring succeeded" should rest on **reduced risk and improved changeability**, not counting how many new types were added.

## 10. When Are Basic Types Still a Good Choice?

Primitive Obsession **does not mean banning primitives**. Java systems still need `int`, `long`, `boolean`, `String`, and standard classes. Wrapping every parameter in a custom class can bloat code, add conversion overhead, and obscure flow.

| Case | Basic Type Usually Fine | When to Consider a Domain Type |
| --- | --- | --- |
| Loop indices, offsets in a small function | `int i` and `int index` clear locally | When index represents a domain unit or has cross-API bounds |
| Collection size from a library | `int size` per library contract | When count represents a business rule like order `Quantity` |
| Strings for labels or local logging | `String label`, `String message` | When string is an ID, business status, validated address, or structured code |
| Timestamps / durations | `Instant`, `Duration`, `LocalDate` already express units well | When domain needs specialized time intervals or cross-point invariants |
| Internal algorithm math | `double` or `int` suited to defined precision | When data is money, rates, or strictly constrained units |
| Simple field in an external DTO | Type matching JSON/DB and schema | When entering domain logic needing semantic protection |

Standard types like `Duration`, `Instant`, `UUID`, `BigDecimal`, and `Currency` already eliminate several ambiguities of raw data; do not duplicate them unless adding a valuable domain contract. For example, using `Duration` instead of `long timeout` clarifies units without inventing `TimeoutMillis` in every module.

### Warnings Against Premature Abstraction

- Having 20 different wrappers for counts with no distinct constraints.
- Every addition going through multiple factories just to unwrap an `int`.
- A small DTO change forcing edits across dozens of domain classes due to mixing API and domain boundaries.
- "Smart" constructors calling the network or DB to validate, making value creation have side effects and become hard to test.
- Creating an object just to label a local variable for two lines of code.
- Separate types having identical rules with no domain reason to distinguish them, fragmenting the system needlessly.

Before creating another type, ask: **does it prevent a real invalid state, wrong operation, or likely confusion?** If not, clear variable names, small functions, or boundary checks may be better.

## 11. Code Review: Diagnosing the Smell and Fix Limits

When seeing an API taking multiple `String`s, integers, or `BigDecimal`s, reviewers can ask:

1. **Is meaning hidden?** Can readers tell which value is a percent, fraction, smallest currency unit, or time in milliseconds?
2. **Is parameter swapping a risk?** Do two `String` IDs represent different entities and appear adjacent?
3. **Are invariants enforced consistently?** Can a negative or blank value slip into deep layers?
4. **Which standard types fit?** Are `Duration`, `Instant`, `Currency`, or enums expressive enough?
5. **Are there operations belonging to the value concept?** Money addition, same-currency checks, overflow-safe quantity sums?
6. **Where are new types constructed?** Does external input pass validation before entering the domain?
7. **Are there state-dependent constraints?** Is creating `Quantity` being misused as "guaranteeing stock availability"?
8. **Does the fix preserve contracts?** Are DTO/JSON/DB/serializers and historical data impacted unexpectedly?

A good refactoring suggestion might read:

> "Replace `int quantity` on the order-placement path with `Quantity` so all entry paths reject non-positive values at the same boundary. Keep the `quantity` field unchanged in JSON, convert in the mapper, add boundary tests, and keep inventory checks inside the transaction."

This recommendation states **problem, scope, protection mechanism, and verification criteria**, rather than merely saying "apply DDD" or "eliminate primitives".

### Problems That Do Not Disappear Simply by Changing Types

- **Concurrency race:** two requests reserving stock still need atomic updates or proper transactions.
- **Authorization:** a valid `CustomerId` can still belong to another user.
- **Time-varying business rules:** a price confirmed yesterday may differ from today's price table.
- **Business ordering errors:** a cancelled order must not return to paid state.
- **Data leaks:** syntactically valid `EmailAddress` does not prevent PII from being logged publicly.
- **Data compatibility:** serializers may skip or reject value constructors depending on configuration; adapters must be tested.

A value object is a **guardrail for local values**, not a total guarantee of system-wide quality.

## 12. Practice Exercises

### Exercise 1 — Detect Code Smells

Given the method:

```java
void reserve(
        String accountId,
        String itemId,
        int quantity,
        long timeout,
        String status);
```

Point out domain concepts that may be loosely represented: ID types, quantity, timeout units, and status. Propose suitable Java types or value objects for each field, naming **one concrete bug** each change aims to prevent. Explain why custom wrappers are unnecessary for every local variable.

### Exercise 2 — Quantity Constraints

Design `Quantity` accepting only positive integers. Add overflow-safe `plus` and write tests for 0, -1, 1, `Integer.MAX_VALUE`. Distinguish `Quantity`'s intrinsic invariant from sufficient-stock checks at order placement.

### Exercise 3 — Discount Units

An API receives `discountPercent` as 20, while the calculation service expects a ratio from 0 to 1. Write an explicit mapper converting to `DiscountRate`, testing 0%, 20%, 100%, and 200%. State the risk of keeping both as `BigDecimal` generically named `discount`.

### Exercise 4 — Checking Money and Rounding

Given price 1.23 USD, quantity 3, and 10% discount. Under the `HALF_UP` rounding policy **after computing the line total**, what should the result be? Use `Money`, `UnitPrice`, `Quantity`, and `DiscountRate` to calculate, and write a test forbidding adding USD and VND. Explain why adding two currencies cannot be assumed safe just because both use `BigDecimal`.

### Exercise 5 — Strongly Typed Identifiers

Design `CustomerId` and `OrderId`, both wrapping `UUID`. Write an API taking both types and illustrate a swapped-argument call rejected by the compiler. Give an example where a properly typed ID is still rejected due to authorization.

### Exercise 6 — Separating DTOs From Domain

An endpoint currently receives `String amount`, `String currency`, and `int quantity` and passes them straight through three services. Propose mapper placement, domain types, and validation-error handling while keeping external JSON unchanged. Identify API/serializer tests and risks with legacy data.

### Exercise 7 — Records Holding Mutable Data

Explain why `record Tags(List<String> values) {}` does not guarantee deep immutability. Design defensive copying and write a test proving mutating the source list does not change the value object. If elements are mutable objects, what else is needed?

### Exercise 8 — Choosing Abstraction Level

Compare three cases: `int i` in a loop, `Duration` for a timeout, and `BigDecimal` for multi-currency order totals. Identify which needs no custom type, which already has a suitable standard-library type, and which benefits from a domain value object.

### Exercise 9 — Refactoring a Real Processing Path

Pick an API taking raw data with at least two domain constraints. Write the six-step plan from section 9: contract, baseline tests, new types, mapper, migrating callers, testing/regressions. Clearly mark which parts are **behavior-preserving refactoring** and which are **bug fixes**.

**Self-assessment criteria:** learners distinguish *Java types* from *domain semantics*, spot unit or range bugs, enforce intrinsic invariants in constructors, keep state-dependent conditions at the right boundaries, and prove refactoring preserves correctness with suitable tests.

## Takeaways

**Primitive Obsession signals that a domain concept has been collapsed into overly generic data.** When quantities, unit prices, currencies, rates, or IDs carry their own rules, a named value type with clear invariants can prevent many bugs right at data-creation boundaries. In Java, `record` and immutable classes help express contracts, yet require attention to normalization, value equality, units, operations, and internal mutable data. There is no need to wrap every primitive: target real risks, keep DTOs and storage compatible, refactor incrementally, and verify behavior. The ultimate goal is code that is **understandable, reliable, and safe to change**, not maximizing the number of data types.
