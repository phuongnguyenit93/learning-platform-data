# Designing records with validation and preserving data invariants

## 1. Using records to represent data with well-defined values

In Java 21, `record` is a type declaration form for objects whose data state is determined by a fixed set of components. Records fit value objects, query results, exchange messages, and clearly structured DTOs.

When you declare a record, the compiler provides default members based on the component list if you do not declare them yourself: `private final` fields, accessors with the same names as the components, a canonical constructor, and implementations of `equals`, `hashCode`, and `toString`. A record is `final`, extends `java.lang.Record` directly, and cannot declare additional instance fields beyond its components. You can still declare methods, additional constructors, static fields, static methods, and implement interfaces.

Simple example:

```java
public record CustomerId(String value) {
}
```

The record above has component `value`, accessor `value()`, and a canonical constructor taking a `String`. However, a bare record declaration does not guarantee valid data. `new CustomerId(null)` can still be called if the constructor performs no checks. To preserve invariants, every object creation path needs to go through a constructor with appropriate validation.

An invariant is a condition that must always hold true for every valid instance. For example: a customer ID is not empty, an order quantity is greater than 0, an end date is not before a start date, or a list of tags cannot be modified from outside.

## 2. Using a compact constructor to validate and normalize data

With records, the common way to validate data is to declare a **compact canonical constructor**. This syntax avoids repeating the parameter list and manually assigning each field:

```java
import java.util.Objects;

public record CustomerId(String value) {
    public CustomerId {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("Customer ID must not be blank");
        }
    }
}
```

In a compact constructor, the component names act as constructor parameters. The compiler automatically assigns parameter values to the corresponding fields after the constructor body finishes. Therefore, you can reassign parameters to normalize data, but do not write `this.value = value` inside a compact constructor.

The code above performs two kinds of checks:

- `Objects.requireNonNull` rejects `null` and identifies the offending component.
- `strip()` removes leading and trailing whitespace; then it checks for an empty string and throws `IllegalArgumentException` if the data is invalid.

Normalize before checking conditions that depend on the normalized value. For example, if an identifier is case-insensitive, you can normalize using `toUpperCase(Locale.ROOT)` so the result does not depend on the runtime machine's default locale.

## 3. Example of a record with multiple invariants

An order line item might need to enforce these rules: the SKU must not be blank, quantity must be positive, unit price must be non-negative, and the list of tags must remain stable after object creation.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public record OrderLine(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        List<String> tags
) {
    public OrderLine {
        sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku must not be blank");
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than zero");
        }

        unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }

        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
        if (tags.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("tags must not contain blank values");
        }
    }
}
```

Every call to the canonical constructor runs through this validation, even when code calls `new OrderLine(...)` directly. Once the constructor finishes, the instance has a normalized SKU, a valid quantity, a non-negative unit price, and a tag list that cannot be modified via its accessor.

Usage example:

```java
var line = new OrderLine(
        " ab-120 ",
        2,
        new BigDecimal("19.90"),
        List.of("sale", "gift")
);

System.out.println(line.sku());       // AB-120
System.out.println(line.quantity());  // 2
```

If a quantity of `0`, a negative unit price, a `null` list, or a blank tag is passed, the constructor rejects instance creation. `List.copyOf` also rejects `null` elements and returns an unmodifiable list.

## 4. Preserving invariants involving multiple components

Not every rule can be checked on a single field in isolation. Some invariants depend on the relationship between multiple components. For instance, a date range must have an end date equal to or after the start date:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        start = Objects.requireNonNull(start, "start");
        end = Objects.requireNonNull(end, "end");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException("end must not be before start");
        }
    }
}
```

When checking cross-field invariants, check for `null` before invoking methods on components. If equal endpoints are allowed, the example above accepts a single-day date range. If the business rule requires the end date to be strictly after the start date, change the condition to `!end.isAfter(start)`.

Other common invariants:

- `minimum <= maximum` for a value range.
- `currency` and `amount` must conform to the chosen currency policy together.
- Status and completion timestamp must be consistent, such as a completed status requiring `completedAt`.
- A set of components must belong to the same data type or version.

Document the policy clearly for each boundary case. Avoid leaving business rules only in comments or in a UI input screen, because other code can still invoke the constructor directly.

## 5. Defensive copies to prevent external modification

A record's fields are `final`, but that only prevents reassigning the reference. It does not make the referenced object immutable. For example, if a record holds a `List<String>`, a mutable list can still be modified through another reference if the record stores the original list directly.

Create an unmodifiable copy when accepting a collection:

```java
import java.util.List;
import java.util.Objects;

public record SearchResult(List<String> items) {
    public SearchResult {
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

For standard collections, `List.copyOf`, `Set.copyOf`, and `Map.copyOf` create unmodifiable collections. They also reject a `null` input collection; `null` elements (or `null` keys/values for maps) are not accepted. Choose this policy when your data does not need to contain `null`.

This is a **shallow copy**. If a collection contains mutable objects, the new collection still holds references to those objects. To guarantee state cannot be mutated indirectly, use immutable elements or create an appropriate copy of each element.

With arrays, extra care is needed because the auto-generated accessor returns the internal array reference directly. If you must use an array, copy both when receiving and when returning it:

```java
import java.util.Objects;

public record Digest(byte[] bytes) {
    public Digest {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

This example protects the array contents from being modified through the input reference or the accessor. However, the `equals` and `hashCode` generated for the record still apply component-level semantics; for arrays, that does not perform content comparison like `Arrays.equals`. If value equality by array contents is needed, you must define `equals` and `hashCode` accordingly or choose a more suitable data type.

## 6. Choosing where to place validation

Validation should be placed where it can protect invariants consistently:

| Rule type | Appropriate location | Example |
|---|---|---|
| Non-null, non-empty, numeric bounds | Compact constructor | `quantity > 0` |
| Relationships between components | Compact constructor | `end` not before `start` |
| Data representation normalization | Compact constructor or static factory | `strip()`, code normalization |
| Parsing external input with multiple formats | Static factory or mapper class | Converting a date string into `LocalDate` |
| Checks depending on database, permissions, or system state | Appropriate service/domain logic | Whether customer ID exists or user is authorized to place an order |

Constructors should perform fast, deterministic checks with no side effects. Do not query a database, send network requests, write files, or depend on mutable external state inside a constructor. Those conditions can change over time and make creating a value object unpredictable.

If input requires parsing or a complex creation workflow, you can provide a static factory:

```java
import java.util.Objects;

public record CustomerId(String value) {
    public CustomerId {
        value = Objects.requireNonNull(value, "value").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }

    public static CustomerId from(String rawValue) {
        return new CustomerId(rawValue);
    }
}
```

A static factory helps name the creation intent or group parsing logic, yet the canonical constructor should still enforce the invariants. If checks exist only in the factory, callers can still bypass the factory and call the constructor directly.

## 7. Choosing exceptions and avoiding inappropriate checks

- Use `Objects.requireNonNull(value, "value")` when a component must have a value. It throws `NullPointerException` with the component name.
- Use `IllegalArgumentException` when a value is present but violates a condition, such as a negative quantity or an invalid date range.
- Do not use `assert` to guard input data. Assertions can be disabled when running the JVM, so they are unsuitable as a mandatory validation mechanism.
- Do not validate only in setters, controllers, or UI input forms. Records have no default setters, and every public constructor must preserve invariants.
- Avoid validation with side effects or time-dependent outcomes, as it makes constructing the same value inconsistent.

If the project uses Jakarta Bean Validation or a similar framework, constraint annotations can supply metadata for integration layers. However, annotations are enforced only when a validator is invoked. For a record's core invariants, the constructor remains the direct safeguard, independent of whether a framework is configured.

## 8. Understanding value equality in records properly

The compiler generates `equals` and `hashCode` based on the components. Therefore, the component list is itself part of the value definition and API contract of the record.

For example, two `CustomerId` instances with the same string after normalization are equal by value:

```java
var first = new CustomerId(" cust-01 ");
var second = new CustomerId("CUST-01");

System.out.println(first.equals(second)); // true
```

When designing components, consider:

- Does each component truly participate in defining the object's value?
- Are values normalized before storage so equality is consistent?
- Does the component type have an `equals` implementation matching the business meaning?
- Could the auto-generated `toString()` inadvertently expose sensitive data?

For example, `BigDecimal.equals` distinguishes scale: `new BigDecimal("1.0")` is not equal to `new BigDecimal("1.00")`, even though the two values compare numerically equal via `compareTo`. If scale is not part of the business meaning, normalize according to a clear policy before storing. Do not arbitrarily set scale or round unless the business rules specify how to handle it.

Every component also appears in an accessor and is typically included in the auto-generated `toString()`. Do not put passwords, secret tokens, or sensitive data into a public record without considering how it is displayed and logged; if needed, override `toString()` or design a more suitable storage type.

## 9. When should and shouldn't you use a record?

Records are appropriate when:

- The object primarily represents a fixed set of values.
- The components are public data and together define equality.
- Invariants can be enforced at creation time.
- State does not need to change after instance creation.

Consider a regular class when:

- The object has a mutable lifecycle with multiple state-changing operations.
- Object identity is independent of all component values.
- Inheritance from another class or a class hierarchy is needed.
- Additional instance fields that are not components are needed, or internal data structures need to be hidden from the public API.
- Internally held values cannot be protected from unintended mutation.

Do not add a component solely to hold a cache or technical state if it does not belong to the record's value. Because components participate in the constructor, accessors, equality, hash code, and string representation, adding or changing a component alters a contract that callers may rely on.

## 10. Checklist for designing safe records

Before putting a record into use, verify:

1. Does the component list accurately represent the data that makes up the object's value?
2. Is it clearly defined which components must be non-`null`?
3. Are value ranges and cross-field invariants validated?
4. Does data need to be normalized before being assigned to components?
5. Are input collections or arrays defensively copied?
6. Are objects inside collections immutable or appropriately protected?
7. Do the auto-generated `equals`, `hashCode`, and `toString` match the data semantics and security requirements?
8. Is validation pure, fast, and independent of external services?
9. Do all constructors uphold the same invariants?

## 11. Official references

- [Java Language Specification, Java SE 21 — Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10): rules for declaring records, components, and constructors.
- [Java SE 21 API — `java.lang.Record`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html): base class of records and contracts for generated methods.
- [Java SE 21 API — `java.util.Objects`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html): utilities for null checks and object operations.
- [Java SE 21 API — `List.copyOf`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection)): creates an unmodifiable list from an input collection.

The key takeaway is to treat the canonical constructor as the boundary for creating valid data. Combining validation, normalization, and defensive copying there ensures every record instance satisfies its invariants from the moment it is created, provided that inner components are also designed not to mutate values unexpectedly.
