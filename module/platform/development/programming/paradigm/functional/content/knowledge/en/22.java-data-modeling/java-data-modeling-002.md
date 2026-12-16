# Constructor Validation in Value Objects

In functional-style software design, data should have **clear meaning**: instead of passing raw strings, integers, or collections throughout the system where every receiver must continually ask "is this value valid?", we can define a **value object** that only permits creating states conforming to domain rules.

For example, an arbitrary integer is not necessarily a valid "ticket quantity": `0`, negative numbers, or numbers above a system limit may be forbidden. Nor is an arbitrary string necessarily a valid product code: it may be empty, contain misplaced whitespace, or include unsupported characters. If those rules are only checked sporadically across controllers, services, and the database, any missed object-creation path can let invalid data enter the core.

**Validating conditions directly inside the constructor** is a design technique that protects an object's invariants: either a value satisfying the contract is created, or object construction fails explicitly. Java supports this through constructors of regular classes and through **`record` canonical/compact constructors**.

Within the **FUNCTIONAL_PROGRAMMING** module, this lesson connects Java data modeling to **pure functions**, immutable data, referential transparency, and separating side effects from the business core. The focus of the **Java Data Modeling** chapter is not "using `record` everywhere," but **making invalid states hard to produce and easy to detect**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **value objects**, **object invariants**, and the meaning of designing "if it can be constructed, it is valid."
2. Identify which rules belong in value construction validation and which belong to use cases, infrastructure, or time-varying state.
3. Write input-validating constructors for **`final` classes with `private final` fields** and for **Java `record`s**.
4. Use a `record` compact constructor to normalize parameters, check for `null`, validate numeric ranges, and verify multi-field relationships.
5. Avoid confusing **`final`/`record`** with deep immutability; apply defensive copying when a constructor receives mutable lists or arrays.
6. Distinguish between **throwing an exception on construction** and **factories returning typed error results**, without using `null` to hide invalid data.
7. Reconstruct objects upon change by **creating a new value and re-checking invariants**, instead of providing setters that break the contract.
8. Write tests for constructors, data boundaries, edge cases, equality, and independence from external state.

## 1. A Value Object Is a Meaningful Value, Not Just a Bag of Attributes

A **value object** is typically identified by **the values of its components** rather than the technical identity of an instance. For instance, two objects representing the product code `"BOOK-001"` can be considered business-equal even if created at different times.

A useful value object generally has these characteristics:

- **Clear domain name:** `Quantity`, `ProductSku`, `DateRange`, `UnitPrice` instead of contextless `int`, `String`, or `List`.
- **Invariants:** certain states are disallowed, such as `Quantity.value() <= 0`.
- **Unchanged after creation:** to change it, we construct a new value under the same contract.
- **Value-based equality:** two values with the same meaningful components are considered equivalent under defined rules.
- **No direct I/O:** constructing and validating a value object is generally an operation determined solely from its inputs.

Contrast:

```java
// Code that does not express domain rules:
void reserve(int quantity) {
    // Is quantity = -3 allowed?
}

// Signature that conveys clearer meaning:
void reserve(Quantity quantity) {
    // Quantity must go through a valid creation path.
}
```

The second signature does not mean the entire use case is automatically safe: remaining inventory, authorization, and write conflicts still require separate checks. However, it **eliminates an entire class of input-data bugs** from functions that only accept a valid `Quantity`.

In domain-driven design, a value object differs from an **entity**: an entity has a stable identity across its lifecycle, whereas a value object emphasizes its attributes and value. An identifier can be **wrapped** inside a value object, even when the object it identifies is an entity.

## 2. Value Invariants Differ from Changing Business Conditions

An **invariant** is a condition that must hold for **every valid instance** of a data type. For example:

\[
\forall q \in \mathrm{Quantity},\quad q.value > 0.
\]

If `Quantity` represents a strictly positive item count, `0` and negative numbers do not belong to its valid domain. The invariant can be enforced by preventing the constructor from creating them.

Not every validation condition is an invariant to stuff into a constructor:

| Condition | Where It Usually Belongs | Why? |
| --- | --- | --- |
| Product SKU is non-empty and matches format | `ProductSku` constructor | Inherent to the value itself |
| Quantity must be a positive integer | `Quantity` constructor | Holds everywhere the type is used |
| Start date is not after end date | `DateRange` constructor | Relationship between components of the **same** value |
| Buyer has sufficient balance at checkout | Use case / transaction | Depends on external data and timing |
| Sufficient inventory in stock | Use case + atomic write check | Stock state can change |
| Discount code is still valid "today" | Policy receiving explicit `now` | Depends on clock and time-based rules |
| Email already exists in database | Service or storage constraint | Requires lookup, subject to race conditions |
| JSON string contains required fields | Boundary decoding layer | Raw input must be parsed before creating domain values |

**Practical rule:** a value object constructor should check **truths determinable solely from its construction arguments**. Do not call a database, API, clock, or random number generator inside a constructor to decide whether the object is valid.

If a rule depends on configurable policy, examine whether it is truly a **type invariant** or a **rule of a specific use case**. For example, `Quantity` might only enforce `> 0`, while the limit "at most 5 tickets per order" belongs to the booking policy; the same `Quantity(8)` may be valid in a restocking workflow.

## 3. Protecting Invariants with a `final` Class Constructor

Before using `record`, look at the traditional approach with a regular class:

```java
import java.util.Objects;

public final class Quantity {
    private final int value;

    public Quantity(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        this.value = value;
    }

    public int value() {
        return value;
    }

    public Quantity plus(Quantity other) {
        Objects.requireNonNull(other, "other");
        return new Quantity(Math.addExact(value, other.value));
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Quantity that)) return false;
        return value == that.value;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(value);
    }

    @Override
    public String toString() {
        return "Quantity[" + value + "]";
    }
}
```

Key points in this `Quantity` example:

1. A `final` class cannot be subclassed to open a path that creates contract-violating state.
2. The `value` field is `private final`, with no setter to alter it after construction.
3. The constructor rejects invalid data **before producing a usable instance**.
4. The `plus` method creates **a new `Quantity`**, and the new value passes through the same constructor. `Math.addExact` rejects overflow with `ArithmeticException`.
5. `equals`/`hashCode` compare by value, matching the purpose of a value object.

The class need not be considered "incapable of throwing": `plus` can fail if addition overflows `int`. What matters is that **no `Quantity` instance with `0` or negative values can exist** through this public API.

Usage example:

```java
Quantity one = new Quantity(1);
Quantity two = new Quantity(2);
Quantity three = one.plus(two);

System.out.println(three.value()); // 3
System.out.println(one.value());   // 1: original value unchanged.

// new Quantity(0);  // IllegalArgumentException.
// new Quantity(-4); // IllegalArgumentException.
```

**Limitation:** this code illustrates standard Java API design, not a security barrier against all forms of reflection, contract-bypassing deserialization, or out-of-language memory modification. For frameworks with custom object-rehydration mechanisms, check how they invoke constructors and enforce domain rules.

## 4. Java `record` Reduces Boilerplate but Does Not Auto-Validate Data

Java 16+ provides **records** to describe data-carrying objects. With Java 17, we can write:

```java
record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}
```

This is a **compact canonical constructor**. Java knows the parameter list from the header `record Quantity(int value)`; we do not need to repeat `int value` or write `this.value = value`.

In a compact constructor, record components are automatically assigned from **the final parameter values** once the constructor body completes normally. If the constructor body throws an exception, construction fails without returning a valid record.

What `record` generates automatically:

- Instance fields for the record components, which are `private final`.
- Accessors such as `value()`.
- `equals`, `hashCode`, and `toString` based on the record components.
- A declarative structure exposing the data parts making up the value.

However, a record **does not automatically know** that `value > 0`. Without a validating constructor, `new Quantity(-10)` can still be created. Nor does `record` **guarantee deep immutability** if a component is a mutable object.

### 4.1. Compact Constructor vs. Full Canonical Constructor

The two approaches below serve the same purpose for the rule `value > 0`, but are **two distinct options**; do not declare both constructors with the same signature in one record.

**Compact form:**

```java
record PositiveNumber(int value) {
    PositiveNumber {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
```

**Full canonical form:**

```java
record PositiveNumber(int value) {
    PositiveNumber(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        this.value = value;
    }
}
```

Both examples use `PositiveNumber` for comparison and should not be placed simultaneously in the same file/package when compiling. The compact form is usually shorter when only validating or normalizing input. In the full canonical form, you are responsible for assigning every component field per Java's rules.

**Visibility rule:** for a `public` record, the canonical constructor cannot have narrower visibility than the record. You cannot make the canonical constructor `private` and expect external callers to be completely blocked from constructing the record, unless the declaration and access design itself adheres to language rules. If you want a single creation path returning typed errors and blocking all external `new` calls, a `final` class with a `private` constructor is often more flexible.

### 4.2. Validating Parameters Before Record Components Are Assigned

Inside a compact constructor body, refer to **the parameter name `value`**:

```java
record NonBlankText(String value) {
    NonBlankText {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "value must not be blank"
            );
        }
    }
}
```

Do not try to read `this.value` before the compact constructor's implicit field assignment. What you are validating and potentially normalizing is the received **parameter**.

## 5. Normalization and Validation Should Follow an Intentional Order

A value object may represent a **canonical representation** so that two equivalent inputs produce the same value. For example, an SKU code with the rules:

- Trim whitespace on both ends.
- Convert to uppercase using a locale-independent rule.
- Accept only 3–12 characters from `A-Z` and `0-9`.

```java
import java.util.Locale;
import java.util.Objects;

record ProductSku(String value) {
    ProductSku {
        Objects.requireNonNull(value, "value");

        value = value.strip().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z0-9]{3,12}")) {
            throw new IllegalArgumentException(
                "SKU must contain 3-12 uppercase letters or digits"
            );
        }
    }
}
```

Usage example:

```java
ProductSku a = new ProductSku(" book001 ");
ProductSku b = new ProductSku("BOOK001");

System.out.println(a.value()); // BOOK001
System.out.println(a.equals(b)); // true

// new ProductSku("a");        // Invalid length.
// new ProductSku("book-001"); // Invalid character per example rule.
```

**Why can we reassign the `value` parameter?** In a record's compact constructor, reassigning or transforming **constructor parameters** is allowed; Java assigns the final parameter values to the corresponding fields. This **differs** from mutating a `final` field after initialization.

A sensible order:

```text
Input value
       |
       v
Check null / compatible type
       |
       v
Domain-permitted normalization
       |
       v
Validate invariants on canonical form
       |
       v
Store canonical form in object
```

However, **not every kind of data can be normalized arbitrarily**. Changing letter case of an identifier string is only valid when the domain contract treats both forms as the same code. For example, do not automatically lowercase the local-part of every email address if the system lacks an explicit equivalence rule. Wrong normalization can **lose information**, not merely make data "cleaner."

### 5.1. Avoiding Default Locale Dependence

`String.toUpperCase()` uses the default locale when appropriate. When domain characters are defined over ASCII as in the SKU code above, `toUpperCase(Locale.ROOT)` eliminates variation across machine default locales. Still, it does not automatically guarantee complex Unicode case rules or compatibility across all identifier types.

### 5.2. Do Not Silently "Fix" Contract-Violating Data

```java
// Anti-pattern if negative numbers are actually invalid input:
record Quantity(int value) {
    Quantity {
        value = Math.max(1, value); // Silently turns -100 into 1.
    }
}
```

This keeps the record looking valid, yet **masks input errors**. For a quantity required to be positive, `-100` should be rejected rather than silently converted to `1`. Normalization should only perform transformations **defined by the domain as meaning-preserving**.

## 6. Checking `null` and Failures in Constructors

For reference-typed components, records do not automatically reject `null`. We must explicitly decide which fields are required:

```java
import java.util.Objects;

record CustomerName(String value) {
    CustomerName {
        Objects.requireNonNull(value, "value");
        value = value.strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                "Customer name must not be empty"
            );
        }
    }
}
```

`Objects.requireNonNull` throws `NullPointerException` if the argument is `null`. `IllegalArgumentException` here signals an argument of the right type that violates the value domain. In practice, maintain a **consistent contract** so callers know which exceptions denote invalid user input versus programming errors.

Common options:

| Approach | When Appropriate | Caveats |
| --- | --- | --- |
| `Objects.requireNonNull(x)` | `null` is a programming contract violation | Throws `NullPointerException`; signals a developer error, does not automatically imply HTTP 400 |
| `throw new IllegalArgumentException(...)` | Data falls outside the value object's valid domain | Should carry a clear message/type, not mixed with I/O errors |
| Factory returning `Result`/`Either` | Untrusted input; detailed errors need display | Requires a typed error channel; internal constructor should still guard invariants |

**Do not treat "a constructor can throw" as impure in the same sense as I/O.** A constructor that uses only its arguments and modifies no external state can be viewed as a **deterministic computation undefined for some inputs**: invalid input leads to an explicit failure. If the application needs to model failures as **data**, a factory returning a typed result makes composition and testing clearer.

## 7. Validating Cross-Field Relationships: Whole-Value Invariants

Some invariants cannot be checked on individual fields in isolation. For instance, a date range is only valid if the start date is **not after** the end date.

```java
import java.time.LocalDate;
import java.util.Objects;

record DateRange(LocalDate start, LocalDate end) {
    DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                "start must not be after end"
            );
        }
    }

    boolean contains(LocalDate date) {
        Objects.requireNonNull(date, "date");
        return !date.isBefore(start) && !date.isAfter(end);
    }
}
```

Usage:

```java
import java.time.LocalDate;

DateRange range = new DateRange(
    LocalDate.of(2027, 1, 1),
    LocalDate.of(2027, 1, 31)
);

System.out.println(range.contains(LocalDate.of(2027, 1, 20)));
// true

// new DateRange(LocalDate.of(2027, 2, 1),
//               LocalDate.of(2027, 1, 1)); // error.
```

This example's contract allows `start.equals(end)`: that represents a single-day range. If business rules require a strictly positive duration, the condition must change to `!start.isBefore(end)` to reject equal dates.

**Key takeaway:** whole-value invariants are checked **once all components are present**. Putting `start <= end` separately inside individual field setters easily allows invalid intermediate states. A constructor receiving all required data avoids that problem.

## 8. `record` and `final` Alone Do Not Guarantee Deep Immutability

Consider a record holding a list:

```java
import java.util.List;

record Team(List<String> members) {}
```

The record's `members` field is `final`, yet **the referenced `List` object may be mutable**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("An"));
Team team = new Team(original);

original.add("Bình");
System.out.println(team.members()); // [An, Bình]
```

If `Team` is meant to be a value object with fixed members, this is an **immutability leak**: the caller can mutate `original` after `Team` has been created. A **defensive copy** is required:

```java
import java.util.List;
import java.util.Objects;

record Team(List<String> members) {
    Team {
        Objects.requireNonNull(members, "members");
        if (members.isEmpty()) {
            throw new IllegalArgumentException(
                "Team must have at least one member"
            );
        }

        members = List.copyOf(members);
    }
}
```

For `List<String>` in this example:

- `List.copyOf` produces a list that forbids modification through the returned list's API; the source list may be a mutable implementation.
- If the list contains `null`, `List.copyOf` throws `NullPointerException` per its contract.
- The resulting list becomes the record component, so mutating the original list does not alter `Team.members()`.
- `String` is immutable, so there are no mutable element objects to protect in this example.

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("An"));
Team team = new Team(original);

original.add("Bình");
System.out.println(team.members()); // [An]

// team.members().add("Chi");
// UnsupportedOperationException at runtime.
```

**Guarantee note:** `List.copyOf` does not necessarily allocate a new memory region if the input is already a suitable unmodifiable list, yet the contract guarantees an API-unmodifiable list. Do not design around `==` reference assumptions.

### 8.1. Shallow Copying Does Not Protect Mutable Element Objects

```java
import java.util.List;

final class MutableMember {
    String name;
    MutableMember(String name) {
        this.name = name;
    }
}

record MutableTeam(List<MutableMember> members) {
    MutableTeam {
        members = List.copyOf(members);
    }
}
```

The list cannot have elements added or removed through the accessor, yet `MutableMember.name` can still change. If the value object requires deep immutability, use immutable elements (such as a record containing only `String`) or create appropriate copies of each mutable element; reference ownership design must be consistent.

### 8.2. What If a Component Is an Array?

Java arrays are always mutable:

```java
record Bytes(byte[] value) {}
```

Even if the array is cloned in the constructor, the default accessor `value()` still returns the internal array reference; callers can mutate it and break the invariant. For array data, a regular class with **defensive copying on both input and output** is usually more suitable:

```java
import java.util.Arrays;
import java.util.Objects;

final class ImmutableBytes {
    private final byte[] data;

    ImmutableBytes(byte[] source) {
        Objects.requireNonNull(source, "source");
        data = source.clone();
    }

    byte[] toArray() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ImmutableBytes that
            && Arrays.equals(data, that.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

This also enables comparing **array contents**. If `record Bytes(byte[] value)` is used directly, `equals`/`hashCode` use the array component; standard arrays compare by **reference identity** in `equals`, not byte-by-byte. Therefore, a record is not the optimal choice for every mutable data structure.

## 9. Numbers and Money: Avoid "Type-Valid" Values That Are Semantically Wrong

For quantities, `int` and `long` avoid floating-point errors, yet still have bounds and can overflow. For money, `double` easily introduces representation errors; many systems use `BigDecimal` alongside an explicit currency policy.

For example, `UnitPrice` storing a non-negative price rounded **without automatic rounding** to two decimal places:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record UnitPrice(BigDecimal amount) {
    UnitPrice {
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must not be negative"
            );
        }

        amount = amount.setScale(2, RoundingMode.UNNECESSARY);
    }
}
```

Contract:

- Price `0` is permitted in this example (promotional or free items).
- `amount.signum() < 0` rejects negative numbers.
- `setScale(2, RoundingMode.UNNECESSARY)` normalizes the price to two decimal places **if reducing scale requires no rounding**; if rounding would be needed, it throws `ArithmeticException`.
- Avoid `new BigDecimal(0.1)` from a `double` literal when exact decimal `0.1` is intended; prefer `new BigDecimal("0.10")` or a suitable decimal parser.

```java
import java.math.BigDecimal;

UnitPrice a = new UnitPrice(new BigDecimal("12.5"));
UnitPrice b = new UnitPrice(new BigDecimal("12.50"));

System.out.println(a.amount());  // 12.50
System.out.println(a.equals(b)); // true

// new UnitPrice(new BigDecimal("12.345"));
// ArithmeticException: cannot reduce scale to 2 without rounding.
```

**Why normalize scale?** `BigDecimal.equals` compares both value and **scale**; for example, `new BigDecimal("12.5").equals(new BigDecimal("12.50"))` is `false` even though `compareTo` reports they are numerically equal. Normalizing to scale 2 aligns the record's `equals` relation with the example's rule "prices have two decimal places."

**Domain limitation:** this is only a price model for a system **that specifies two decimal places**. Real currencies have different minor-unit rules; `UnitPrice` contains no currency code, so it must not be used to add USD and VND prices indiscriminately. A complete `Money` value object must represent the currency, corresponding scale/rounding policy, and check currency match before addition.

### 9.1. Avoid Validating Data with Overflowing Arithmetic

```java
record TicketCount(int value) {
    TicketCount {
        if (value < 1) {
            throw new IllegalArgumentException("Must be positive");
        }
    }
}

TicketCount a = new TicketCount(Integer.MAX_VALUE);
TicketCount b = new TicketCount(1);

// int total = a.value() + b.value(); // Overflows to negative.
int total = Math.addExact(a.value(), b.value());
// ArithmeticException instead of returning a wrong negative "count".
```

Even if the constructor allows every `int > 0`, adding two valid values can exceed `int` range. **Operand invariants do not automatically guarantee that operation results stay within the valid domain.** Every operation producing a new value must pass through the constructor or report an explicit error when the calculation is invalid.

## 10. Composing Immutable Structures to Aggregate Multi-Value Rules

When a value object contains other value objects, invariants can be **layered**. For example:

```java
import java.math.BigDecimal;
import java.util.Objects;

record OrderLine(
    ProductSku sku,
    Quantity quantity,
    UnitPrice unitPrice
) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(unitPrice, "unitPrice");
    }

    BigDecimal lineTotal() {
        return unitPrice.amount()
            .multiply(BigDecimal.valueOf(quantity.value()));
    }
}
```

Conditions for this example to hold:

- `ProductSku` has validated the code and stored the canonical form.
- `Quantity` has guaranteed a positive count.
- `UnitPrice` has guaranteed a non-negative price with scale two.
- `OrderLine` only needs to prevent required components from being `null` and enforce **line-specific rules**, if any.

`lineTotal` is a **pure function** over its component values: it reads data, computes a new result, writes to no database, and mutates no original object. In this example, quantity is `int` and money uses `BigDecimal`, so there is no machine-integer overflow as with `int` multiplication; however, very large computations still carry memory/CPU costs to manage.

An advantage of the "validated types" model is that higher-level functions **do not have to repeat `quantity > 0` checks everywhere**, provided every creation path for `Quantity` preserves the invariant.

### Do Not Create Too Many Classes Just to Beautify Signatures

Do not wrap every `String` and `int` in its own class in every problem. Choose a value object when there is an **invariant, unit of measure, equality rule, domain behavior, or type-confusion risk** worth protecting. For instance, `LengthInMeters` and `WeightInKilograms` prevent mixing up two `double` units; a one-off UI flag likely does not warrant its own value object.

## 11. Rejecting Constructors or Factories Returning Typed Errors?

A throwing constructor makes the contract **"an invalid value can never be constructed successfully"** crystal clear. Yet at the boundary receiving **unvalidated user input**, an error may be a *normal* expected outcome needing detailed reporting, not an unexpected failure.

Two common design patterns exist:

**Approach A — validating constructor throwing exceptions:**

```java
try {
    ProductSku sku = new ProductSku(rawSku);
    // Use the valid value.
} catch (IllegalArgumentException exception) {
    // Report SKU violates contract.
}
```

The snippet above assumes `rawSku` is non-null; if `null` is also an expected UI input, handle that branch or unify exception handling. Do not lump every `RuntimeException` into "invalid SKU," as that hides programming bugs and infrastructure errors.

**Approach B — factory returning results as data:**

```java
sealed interface SkuCreation
    permits SkuCreation.Valid, SkuCreation.Invalid {

    record Valid(ProductSku value) implements SkuCreation {}
    record Invalid(String message) implements SkuCreation {}
}

class ProductSkuFactory {
    static SkuCreation create(String raw) {
        if (raw == null) {
            return new SkuCreation.Invalid("SKU is required");
        }

        try {
            return new SkuCreation.Valid(new ProductSku(raw));
        } catch (IllegalArgumentException exception) {
            return new SkuCreation.Invalid(
                "SKU must contain 3-12 letters or digits"
            );
        }
    }
}
```

Callers handle it explicitly:

```java
SkuCreation created = ProductSkuFactory.create(" book001 ");

if (created instanceof SkuCreation.Valid success) {
    System.out.println(success.value().value()); // BOOK001
} else if (created instanceof SkuCreation.Invalid failure) {
    System.out.println(failure.message());
}
```

In approach B:

1. The `ProductSku` constructor still protects invariants; **there is no path to create an invalid value object** just because a factory is used.
2. The factory turns a domain validation failure into **a data variant**, freeing UI code from using exceptions for routine validation paths.
3. The factory catches only `IllegalArgumentException` matching the validation contract; it does not swallow arbitrary errors.
4. Typed error codes can replace `message` strings if the UI requires localization or needs to distinguish "too long" from "disallowed characters."

**Separation of concerns:** a factory may perform preliminary format checks to return friendly errors, but the constructor must be the **final barrier** holding invariants across all public creation paths. For complex types, multiple independent input errors can be accumulated using a `Validation` model rather than failing fast; that belongs to **input validation policy**, rather than forcing constructors to return multiple errors at once.

## 12. Raw Data, DTOs, and Value Objects Should Not Be Mixed

An API typically receives JSON, CSV, forms, or messages. The outer layer is responsible for **decoding and validating raw data structure** before creating domain values:

```text
HTTP JSON / CSV / Message
          |
          v
Parse + schema validation     <-- untrusted data
          |
          v
Explicitly typed DTO
          |
          v
Create ProductSku/Quantity/... <-- domain invariants
          |
          v
Use cases receiving value objects
          |
          v
Pure decisions + controlled I/O
```

Simple DTO example:

```java
record OrderLineRequest(String sku, Integer quantity) {}
```

In the DTO, `quantity` is `Integer` so it can be `null`, reflecting that input data **may be missing**. Meanwhile, `Quantity` in the domain uses positive `int` and does not accept a missing state. The conversion layer decides:

```java
import java.util.Objects;

record OrderLineValues(ProductSku sku, Quantity quantity) {
    OrderLineValues {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
    }
}

class RequestMapper {
    static OrderLineValues toDomain(OrderLineRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }
        if (request.sku() == null) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (request.quantity() == null) {
            throw new IllegalArgumentException("Quantity is required");
        }

        return new OrderLineValues(
            new ProductSku(request.sku()),
            new Quantity(request.quantity())
        );
    }
}
```

`OrderLineValues` also checks for `null` in its constructor, because it can be constructed from places other than `RequestMapper`. The mapper only handles distinguishing missing raw fields before calling constructors; the value objects continue protecting their own invariants. Do not rely on every caller going through a single mapper to preserve contracts of types with public creation APIs.

### Do Not Coerce Raw Data into Domain Types via Casting

```java
// Wrong intent if source is JSON or unvalidated data:
// Quantity quantity = (Quantity) rawJsonValue;
```

A cast only checks/asserts reference type at runtime; it does not turn `-2` into a `Quantity`. Use a parser/decoder and invoke a constructor or factory so the data is genuinely validated.

### Can Bean Validation Tools Replace Constructors?

Annotations such as `@NotNull`, `@Positive`, and `@Valid` in the Jakarta Bean Validation ecosystem are helpful when a framework **executes validation** at appropriate boundaries. However, **placing annotations on fields or record components does not by itself block manual `new` calls**.

If the design requires invariants **at all times**, constructors or factories must enforce them directly or via mandatory application creation mechanisms. Framework validation usually serves as a supplement for richer input error reporting, not a promised replacement for domain invariants.

## 13. Do Not Put I/O, Time, or State Policies in Constructors

Anti-pattern example:

```java
class Coupon {
    Coupon(String code) {
        // Avoid:
        // - calling the database to check whether the code was used;
        // - making HTTP calls to check access permissions;
        // - calling LocalDate.now() to decide dynamic validity;
        // - logging or creating an order inside the constructor.
    }
}
```

Those operations create problems:

- The constructor becomes hard to test due to clock, network, or external service dependencies.
- Initializing a **value** can inadvertently trigger side effects.
- Conditions like "not expired" can change after the object is constructed, so a **one-time** constructor check cannot guarantee perpetual validity.
- Checking "in stock" or "unused code" is prone to race conditions between read and write time.

A better model lets the **value object represent its intrinsic data**, while a business function checks conditions against a timestamp or snapshot provided by an outer layer:

```java
import java.time.LocalDate;
import java.util.Objects;

record CouponPeriod(DateRange validity) {
    CouponPeriod {
        Objects.requireNonNull(validity, "validity");
    }

    boolean isValidOn(LocalDate today) {
        return validity.contains(today);
    }
}
```

`isValidOn` is a **pure function** because the date `today` is passed explicitly. Using `LocalDate.now()` inside would make the result depend on execution time hidden from the signature. The orchestrating layer reads the clock once and passes `today` to the decision function; in distributed systems or sensitive deadline checks, timezone and reference time must also follow a consistent policy.

A **constructor invariant** does not replace **transactional** checks. For example, `Quantity(3)` is type-valid, yet booking 3 tickets when only 2 remain must still be rejected by the use case and atomic write mechanism.

## 14. Updating Value Objects by Creating New Values

When data is designed to be immutable, a "modification" behavior should be a transformation **returning a new object**:

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }

    Quantity increasedBy(int additional) {
        if (additional < 0) {
            throw new IllegalArgumentException(
                "additional must not be negative"
            );
        }
        return new Quantity(Math.addExact(value, additional));
    }
}
```

```java
Quantity first = new Quantity(2);
Quantity second = first.increasedBy(3);

System.out.println(first.value());  // 2
System.out.println(second.value()); // 5
```

`increasedBy` does not mutate `first`; every result passes through the constructor again, preserving the `value > 0` invariant. Overflow is reported explicitly instead of returning a negative number.

For multi-component records, you can write **with-methods**:

```java
import java.util.Objects;

record CartLine(ProductSku sku, Quantity quantity) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
    }

    CartLine withQuantity(Quantity newQuantity) {
        return new CartLine(sku, newQuantity);
    }
}
```

This is useful in the **functional core**: functions take an old value, return a new value, and leave the old object intact. However, do not mechanically copy every large structure; evaluate data size, reference ownership, and appropriate immutable data structures.

### Type Invariants Differ from Transactional Invariants

If changing `CartLine` quantity means the order total must also be recalculated, that may be an **aggregate or use-case rule**, not always `CartLine`'s responsibility. Design must distinguish **local invariants** ("positive quantity") from **cross-object invariants** ("order total matches line items in the current transaction").

## 15. Serialization, ORM, and Object Rehydration Paths

Constructor validation is only effective if actual object creation and rehydration paths **do not bypass invariants**.

In modern Java, watch out for these scenarios:

- **JSON → record:** a mapper may invoke a record's canonical constructor, yet invocation rules, defaults, type conversions, and error handling depend on library/configuration. Never assume every mapper preserves invariants solely because the domain uses records.
- **ORM/entity hydration:** ORM frameworks often impose their own constructor, proxy, and lifecycle requirements; mutable ORM-managed entities may be unsuited to serve directly as immutable value objects. Separate domain value objects and persistence-boundary mappers/adapters can be used.
- **Java serialization or specialized frameworks:** verify the restoration mechanism and when invariants are enforced; treat untrusted inputs as a boundary requiring validation.
- **Reflection:** privileged code can perform operations outside standard initialization APIs. Constructors are not an absolute security boundary.

Validation principle:

```text
External data source
        |
        v
Adapter/decoder
        |
        v
Invariant-checking constructor/factory
        |
        v
Domain receives only valid values
```

For systems with bad historical data or ongoing schema migrations, use a controlled **migration/repair** strategy rather than silently letting value objects hold invalid state "just to keep running." When valid data cannot be recovered, report errors with sufficient internal diagnostics and do not let invalid values enter business flows as successes.

## 16. Testing Constructors: Test What Is Rejected Too

Good constructor validation tests should cover **valid values, boundary values, and every kind of invalid input**.

Framework-free test helper example:

```java
class ConstructorChecks {
    static void expectIllegalArgument(Runnable action) {
        try {
            action.run();
            throw new AssertionError(
                "Expected IllegalArgumentException"
            );
        } catch (IllegalArgumentException expected) {
            // Expected error channel.
        }
    }

    static void checkQuantity() {
        Quantity one = new Quantity(1);
        if (one.value() != 1) {
            throw new AssertionError("Incorrect quantity");
        }

        expectIllegalArgument(() -> new Quantity(0));
        expectIllegalArgument(() -> new Quantity(-1));
    }
}
```

This example enables quick verification; in real projects, use a test framework such as JUnit with structured test-case assertions. `expectIllegalArgument` should only be used for constructors whose contract throws `IllegalArgumentException`; for `Objects.requireNonNull`, test `NullPointerException` separately.

### 16.1. Test Matrix for Three Value Objects

| Type | Input | Expected Outcome |
| --- | --- | --- |
| `Quantity` | `1` | Succeeds |
| `Quantity` | `0`, `-1` | `IllegalArgumentException` |
| `ProductSku` | `" book001 "` | Succeeds; stores `"BOOK001"` |
| `ProductSku` | `null` | `NullPointerException` per example contract |
| `ProductSku` | `"ab"`, `"bad-code"` | `IllegalArgumentException` |
| `DateRange` | `start == end` | Succeeds per example rule |
| `DateRange` | `start.isAfter(end)` | `IllegalArgumentException` |
| `DateRange` | Either date is `null` | `NullPointerException` |
| `UnitPrice` | `"12.5"` | Succeeds; normalized to scale `12.50` |
| `UnitPrice` | `"-0.01"` | `IllegalArgumentException` |
| `UnitPrice` | `"12.345"` | `ArithmeticException` from `UNNECESSARY` |

### 16.2. Testing Equality After Normalization

```java
ProductSku a = new ProductSku(" book001 ");
ProductSku b = new ProductSku("BOOK001");

if (!a.equals(b) || a.hashCode() != b.hashCode()) {
    throw new AssertionError(
        "Equivalent SKU values must compare equally"
    );
}
```

When a value object has normalization rules, **`equals` and `hashCode` must reflect the chosen normalization**. This is especially critical when using value objects as `HashMap` keys or `HashSet` elements.

### 16.3. Testing Defensive Copies via Two Mutation Paths

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Bình");
if (!team.members().equals(List.of("An"))) {
    throw new AssertionError(
        "Source mutation changed value object"
    );
}

try {
    team.members().add("Chi");
    throw new AssertionError("Expected unmodifiable list");
} catch (UnsupportedOperationException expected) {
    // List cannot be modified through accessor.
}
```

This test only proves the `String` list is protected per contract; if elements are mutable objects, write dedicated tests mutating the inner objects as analyzed in Section 8.1.

### 16.4. Property-Based Testing

Alongside example values, properties can be checked:

1. Every successfully created `Quantity` satisfies `value() > 0`.
2. Every successfully created `ProductSku` matches `[A-Z0-9]{3,12}`.
3. For every successfully created `DateRange`, `!start().isAfter(end())`.
4. `new ProductSku(sku.value()).equals(sku)` for valid `sku`.
5. Creating `Team` from a valid list does not let mutations on the source list alter `Team`'s contents.

Property-based testing can uncover edge cases missed by manual examples, yet still depends on **correct invariant definitions**; it does not prove that business rules sit in the right layer.

## 17. Common Design Mistakes

| Misconception or Anti-Pattern | Accurate Understanding and Fix |
| --- | --- |
| "`record` automatically forbids `null` and negative numbers." | Records generate structure, unaware of domain invariants; write validating constructors. |
| "`final` makes all child objects immutable." | `final` fixes the variable/field reference; referenced object contents may remain mutable. |
| "One validation pass in the controller is enough." | Creation paths may exist in tests, batches, workers, mappers, or services; value objects must guard their own invariants. |
| "All bad inputs should silently become default values." | Normalize only when meaning is preserved; reject contract-violating input explicitly. |
| "Constructors should query the database for uniqueness." | Uniqueness depends on shared state; requires constraints/transactions or use cases, not pure value invariants. |
| "`List.copyOf` makes inner elements immutable too." | Only creates an API-unmodifiable list; mutable elements still share references. |
| "Records holding arrays automatically compare element-by-element." | Arrays use reference equality; use a value class with `Arrays.equals`/`hashCode` or another model. |
| "Using `double` for money is always exact." | Financial decimals need appropriate representations/units and rounding policies. |
| "`BigDecimal.equals` checks only numeric value." | It checks scale too; normalize consistently if `12.5` should equal `12.50`. |
| "If two `Quantity` values are valid, their sum is always valid." | Overflow can occur; operations producing new values must still validate. |
| "If a factory returns typed errors, constructors may skip validation." | Constructors are the invariant barrier across all open creation paths; factories only improve the error channel. |
| "A valid value object proves a transaction can commit." | Stock, permissions, expiry, and other states must be checked in the use case/transaction. |
| "Adding annotations makes every `new` call run validation." | Only true with an active validation interceptor; manual `new` does not invoke Bean Validation by default. |
| "Immutability forces countless classes." | Create value objects only when invariants, units, or domain behaviors bring clear value. |

## 18. Practice Exercises

### Exercise 1 — Writing an Invariant for Quantity

Given:

```java
record Quantity(int value) {}
```

Requirement: quantity must be positive. Update the record so `new Quantity(0)` and `new Quantity(-2)` are rejected.

**Suggested Answer:**

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}
```

### Exercise 2 — Finding Bugs in a Record Holding a List

```java
record Tags(List<String> values) {
    Tags {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Empty tags");
        }
    }
}
```

**Question:** Can the record be created with `null`? Can the original list be modified after creating the record? Propose fixes.

**Answer:** `null` causes `values.isEmpty()` to throw an unclear `NullPointerException`; check `Objects.requireNonNull(values, "values")`. The mutable source list also remains shared; normalize via `values = List.copyOf(values)` in the compact constructor. For lists containing mutable elements, also address deep immutability.

### Exercise 3 — Does Normalization Alter Meaning?

```java
record ProductSku(String value) {
    ProductSku {
        value = value.strip().toUpperCase();
    }
}
```

**Question:** What is missing in this snippet?

**Answer:** Missing `null` check before `strip()`, missing format/length checks per contract, dependence on default locale in `toUpperCase()`, and most importantly, no confirmation that the SKU domain treats uppercase and lowercase as equivalent. Use `Locale.ROOT` only when code rules permit.

### Exercise 4 — Validating Multi-Field Relationships

Write `DateRange(LocalDate start, LocalDate end)` allowing equal dates while forbidding `start > end`.

**Answer:** Use a compact constructor, check that `start` and `end` are non-null, then `if (start.isAfter(end)) throw new IllegalArgumentException(...)`. The check depends solely on arguments, keeping it pure and easy to test.

### Exercise 5 — Records with Arrays and Equality

```java
record Digest(byte[] bytes) {}
```

Are two instances created from two distinct arrays with identical contents considered equal by the default record? Why?

**Answer:** No. Arrays use reference `equals`, and records default to component equality. Additionally, the array can be mutated after record creation or through the accessor. Switch to a `final` class cloning on input/output with `Arrays.equals` and `Arrays.hashCode`, as in the `ImmutableBytes` example.

### Exercise 6 — Input Errors vs. System Errors

A controller receives quantity as the string `"abc"`, then calls `new Quantity(Integer.parseInt(raw))`. If `parseInt` fails, what kind of error is that? Should every `RuntimeException` be caught and turned into "missing quantity"?

**Answer:** That is an input parsing error, which should be classified and reported appropriately. Do not swallow arbitrary exceptions as missing data; other exceptions may indicate bugs or infrastructure failures. A DTO/decoder can return `Result<ParseError, Quantity>` when modeling errors as data.

### Exercise 7 — Data Invariants vs. Transactional Consistency

`Quantity(3)` is valid, yet only 2 items remain in stock. Should the `Quantity` constructor access the database to prevent constructing this value?

**Answer:** No. "Positive quantity" is `Quantity`'s invariant; "sufficient stock to ship 3" is a **state-dependent condition** checked by the use case/transaction at execution time. Even if stock was checked earlier, commits must still guard against race conditions.

### Exercise 8 — `BigDecimal` and Comparison

Why is `new BigDecimal("12.5").equals(new BigDecimal("12.50"))` `false`? How can `UnitPrice` treat them as the same price?

**Answer:** `BigDecimal.equals` distinguishes scale. The constructor can normalize valid values to a uniform scale of 2 via `setScale(2, RoundingMode.UNNECESSARY)`; if an input requires rounding, reject it or apply an explicit rounding policy.

### Exercise 9 — New Value Objects Replacing Old Values

Propose a `withQuantity(Quantity q)` method for `CartLine(ProductSku sku, Quantity quantity)`.

**Answer:** `return new CartLine(sku, q);`, with `CartLine`'s constructor validating all required fields are non-null. The old object remains unchanged; the new object is re-validated.

### Exercise 10 — Choosing Where to Validate

Classify these checks: value object constructor, decoding boundary, or use case/transaction?

1. SKU consists only of alphanumeric characters per rule.
2. JSON lacks the required `quantity` field.
3. User lacks permission to pay for the order.
4. `DateRange` has end date before start date.
5. A coupon was already redeemed by another user during checkout.
6. A `BigDecimal` price needs the right scale for the modeled currency.

**Answer:** (1), (4), (6) fit value object constructors once value domains are defined; (2) fits the decoding/input-validation layer; (3), (5) require use cases, authorization, and consistent transactional mechanisms. (6) also requires currency-specific rules, rather than applying scale 2 to every currency.

## 19. Constructor Design Checklist for Java Value Objects

1. **Define specific invariants:** what conditions must this object always satisfy solely from its components?
2. **Distinguish error kinds:** wrong type, `null`, out-of-domain value, or external state failure?
3. **Choose the construct:** `record` is concise for mostly immutable data; a `final` class is more flexible for constructor control, caching, or advanced defensive copying.
4. **Check `null` before accessing properties:** do not let a cryptic `NullPointerException` surface due to an unchecked input contract.
5. **Normalize intentionally:** `strip`, uppercase, scale, or sort only when the domain treats those forms as equivalent.
6. **Validate after normalization:** ensure the final stored components genuinely satisfy the invariant.
7. **Validate multiple fields together:** relations like `start <= end` or matching units must be verified across the whole value.
8. **Protect mutable references:** lists need defensive copies, arrays need input/output copies, and mutable elements need deeper strategies.
9. **Define domain-aligned equality:** records use component equality; watch `BigDecimal.scale`, arrays, and normalized values.
10. **Keep I/O out of constructors:** read databases/clocks/networks in the orchestrating layer and pass facts into decision functions as needed.
11. **Do not swallow errors:** constructors throw contracted exceptions, or factories convert expected failures into typed `Result`/`Either`.
12. **Every creation path must uphold invariants:** inspect ORM, mappers, serialization, and data-recovery adapters.
13. **Transformations yield new instances:** omit setters that expose invalid states; use constructors to re-validate after every change.
14. **Do not confuse validity with committability:** enforce stock, permissions, uniqueness, and race-condition guards in use cases/transactions.
15. **Test boundaries and invariants:** min/max values, `null`, empty strings, scale, overflow, source mutation, equality/hashCode, and disallowed states.

**Conclusion:** validating conditions in constructors turns **value objects into meaningful guarantees**: once code receives a `Quantity`, `ProductSku`, or `DateRange` via a valid creation path, it can rely on verified invariants instead of repeating `if` checks across every layer. Combining constructor validation with **immutable data, defensive copies, explicit errors, and pure transformation functions** makes the Java core much easier to reason about. Still, conditions depending on environment, time, and shared state must be protected at the proper use-case and infrastructure boundaries; no constructor replaces atomic transactions or business policies.
