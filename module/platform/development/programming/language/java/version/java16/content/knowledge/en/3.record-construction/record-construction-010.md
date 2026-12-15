# Named Factory Methods for Domain-Meaningful Ways to Create Records

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson guides you through using named static factory methods to express the domain intent of each way of constructing a record, organizing validation and data conversion consistently.

## Learning Objectives

After this lesson, you will be able to:

- Explain what a static factory method is and distinguish it from a constructor.
- Recognize when a constructor name does not clearly convey domain intent.
- Design factories such as `of`, `from`, `parse`, `copyOf`, or domain-specific names.
- Place shared validation in the canonical constructor and let factories handle source-specific input conversion.
- Choose between overloads and factory methods based on API clarity.
- Understand the limitation of factory methods on `public record` types and choose the right data type accordingly.
- Test the results, input errors, and contracts of each factory.

## 1. What Is a Static Factory Method?

A **static factory method** is a static method that returns an instance of the enclosing type or a compatible type. In a record, this method is usually declared directly inside the record body and calls the canonical constructor to create the instance.

Example:

```java
import java.util.Objects;

public record UserId(String value) {

    public UserId {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value is required");
        }
    }

    public static UserId of(String value) {
        return new UserId(value);
    }
}
```

Usage:

```java
UserId id = UserId.of(" U-100 ");

System.out.println(id.value()); // U-100
```

`UserId.of(...)` is a static factory method. It is not a constructor because:

- It has the `static` modifier.
- It has its own name `of`, not the record name `UserId`.
- It has return type `UserId`.
- It creates the object by calling `new UserId(value)` internally.
- It can be named for its domain meaning and organize logic before creating the record.

A direct constructor call is also valid:

```java
UserId id = new UserId(" U-100 ");
```

Both approaches pass through the canonical constructor, so both apply the `value` validation and normalization.

## 2. Why Use Named Factory Methods?

A constructor always shares the record's name. When a record has multiple creation modes with different meanings, `new` calls can be hard to tell apart from the argument list alone.

For example, a date range might be created under two conventions:

- Closed interval: includes both start date and end date.
- Half-open interval: includes start date but excludes end date.

If both take two `LocalDate` parameters, you cannot declare two constructors that differ only in business meaning because their parameter type signatures are identical.

Factory methods solve this with names:

```java
DateRange.closed(start, end);
DateRange.halfOpen(start, end);
```

Readers understand the range rule right at the call site. However, **renaming a factory alone does not change the semantics of the data**. The record must store or represent that boundary rule; if the record only has two components `start` and `end`, two factories cannot produce two distinct kinds of intervals after initialization. For instance, the record can store an extra component describing the ending boundary:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(
        LocalDate start,
        LocalDate end,
        boolean endInclusive
) {
    public DateRange {
        start = Objects.requireNonNull(start, "start");
        end = Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException("start must not be after end");
        }
    }

    public static DateRange closed(LocalDate start, LocalDate end) {
        return new DateRange(start, end, true);
    }

    public static DateRange halfOpen(LocalDate start, LocalDate end) {
        return new DateRange(start, end, false);
    }

    public boolean contains(LocalDate date) {
        Objects.requireNonNull(date, "date");
        return !date.isBefore(start)
                && (endInclusive
                    ? !date.isAfter(end)
                    : date.isBefore(end));
    }
}
```

The method name becomes part of the API contract, while the `endInclusive` component ensures the object preserves the policy expressed by the factory name.

Named factories are especially useful when:

- There are multiple creation rules from the same parameter types.
- Inputs arrive in different formats.
- There are default values with domain significance.
- Creation requires conversion, normalization, or extra checks.
- Special states such as empty, default, unbounded, or system values need clear expression.

## 3. Common Naming Conventions

A factory name should describe the kind of input or the meaning of the created object. Some common names in Java:

| Name | Common meaning | Example |
| --- | --- | --- |
| `of(...)` | Create from component values already in target types | `Money.of(amount, currency)` |
| `from(...)` | Convert from another data source | `UserId.from(externalId)` |
| `parse(...)` | Parse a string according to a defined syntax | `Version.parse("1.2.0")` |
| `valueOf(...)` | Convert a value per the type's convention | `UserId.valueOf(raw)` |
| `copyOf(...)` | Create a snapshot or copy from other data | `Labels.copyOf(values)` |
| `empty()` | Create a meaningful empty value | `SearchFilter.empty()` |
| Domain name | Clearly state creation intent | `ServerPort.https()`, `DateRange.singleDay(date)` |

These are **naming conventions**, not mandatory Java language rules. Use names consistently within an API and avoid multiple different names for the same behavior without a clear reason.

A factory method can be overloaded like any ordinary Java method, though you should avoid creating too many near-identical signatures that make choosing hard for callers.

## 4. Example: `DateRange` with Meaningful Creation Methods

In this example, consider a simple record representing only a closed date range where both start and end dates are included. We can place shared invariants in the canonical constructor and create factories expressing each use case:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {

    public DateRange {
        start = Objects.requireNonNull(start, "start");
        end = Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                    "start must not be after end"
            );
        }
    }

    public static DateRange closed(
            LocalDate start,
            LocalDate end
    ) {
        return new DateRange(start, end);
    }

    public static DateRange singleDay(LocalDate date) {
        Objects.requireNonNull(date, "date");
        return new DateRange(date, date);
    }

    public static DateRange today() {
        return singleDay(LocalDate.now());
    }
}
```

Usage:

```java
DateRange projectPeriod = DateRange.closed(
        LocalDate.of(2026, 1, 1),
        LocalDate.of(2026, 3, 31)
);

DateRange releaseDay = DateRange.singleDay(
        LocalDate.of(2026, 4, 15)
);

DateRange currentDay = DateRange.today();
```

The names `closed`, `singleDay`, and `today` clearly state the purpose of creating the object. The `today()` factory takes the current date in the JVM's default time zone via `LocalDate.now()`. If the domain requires a specific time zone, accept a `Clock` or `ZoneId` from outside so results are predictable and testable.

Example factory accepting a `Clock`:

```java
public static DateRange today(Clock clock) {
    Objects.requireNonNull(clock, "clock");
    LocalDate date = LocalDate.now(clock);
    return singleDay(date);
}
```

This is an additional method inside the `DateRange` record from the example above; the `Clock`, `LocalDate`, and `Objects` imports are already present in that declaration. Passing `Clock.fixed(...)` in tests makes the result independent of the machine's actual date.

## 5. Distinguishing `of`, `from`, and `parse` by Example

The three names `of`, `from`, and `parse` typically convey three different intents.

### `of`: input is already in component form

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public static UserId of(String value) {
        return new UserId(value);
    }
}
```

`of` directly accepts a value of the same type as the `String` component.

### `from`: converting from a source type

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public static UserId from(long numericId) {
        if (numericId < 0) {
            throw new IllegalArgumentException("id must be non-negative");
        }

        return new UserId(Long.toString(numericId));
    }
}
```

`from` expresses converting a number into `UserId`'s `String` representation. The rule disallowing negative IDs belongs specifically to this input source, while the general invariant on the string value is still checked by the canonical constructor.

### `parse`: parsing a textual format

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
        value = value.strip();
    }

    public static UserId parse(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text is required");
        }

        String prefix = "user:";
        String normalized = text.strip();

        if (!normalized.startsWith(prefix)) {
            throw new IllegalArgumentException(
                    "expected format user:<id>"
            );
        }

        return new UserId(normalized.substring(prefix.length()));
    }
}
```

Usage:

```java
UserId direct = UserId.of("U-100");
UserId converted = UserId.from(100L);
UserId parsed = UserId.parse("user:U-100");

System.out.println(direct.value());    // U-100
System.out.println(converted.value()); // 100
System.out.println(parsed.value());    // U-100
```

All factories return `UserId` yet have distinct input contracts. `parse` validates textual syntax; `from` converts types; `of` accepts values already in component form.

Do not force every record to have all of these names. Add a factory only when there is a distinct, meaningful creation path.

## 6. Place Shared Invariants in the Canonical Constructor

A factory method must not become the sole protector of data if the record can be instantiated directly via `new`.

Example:

```java
public record PageRequest(int page, int size) {

    public PageRequest {
        if (page < 1) {
            throw new IllegalArgumentException("page must be >= 1");
        }
        if (size < 1 || size > 200) {
            throw new IllegalArgumentException(
                    "size must be between 1 and 200"
            );
        }
    }

    public static PageRequest firstPage(int size) {
        return new PageRequest(1, size);
    }

    public static PageRequest of(int page, int size) {
        return new PageRequest(page, size);
    }

    public static PageRequest defaults() {
        return new PageRequest(1, 20);
    }
}
```

Creation ways:

```java
PageRequest first = PageRequest.firstPage(50);
PageRequest custom = PageRequest.of(3, 25);
PageRequest defaults = PageRequest.defaults();
```

The canonical constructor guarantees every `PageRequest` object has valid `page` and `size`, even when a caller writes `new PageRequest(0, 10)` directly.

Factories can validate extra conditions specific to their input source, but should not duplicate all shared invariants across every factory. This prevents one creation path from validating data while another misses a check.

## 7. Factory Methods Can Normalize or Convert Before Calling the Constructor

A factory can make a specific conversion policy explicit before creating the record:

```java
import java.util.Locale;
import java.util.Objects;

public record CountryCode(String value) {

    public CountryCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException(
                    "country code must contain two ASCII letters"
            );
        }
    }

    public static CountryCode fromUserInput(String input) {
        return new CountryCode(input);
    }

    public static CountryCode parseStrict(String input) {
        Objects.requireNonNull(input, "input");

        if (!input.matches("[A-Za-z]{2}")) {
            throw new IllegalArgumentException(
                    "expected exactly two ASCII letters"
            );
        }

        return new CountryCode(input);
    }
}
```

The two factories serve different purposes:

- `fromUserInput` accepts surrounding whitespace and lowercase because the canonical constructor normalizes them.
- `parseStrict` requires the input string to have exactly two ASCII letters before passing it to the canonical constructor.

Afterward, the canonical constructor still applies the shared invariant. The factory checks source-specific requirements; the canonical constructor protects the record's final state.

## 8. Factories for Default Values and Special States

Named factory methods are especially helpful when a default value carries business meaning. Example:

```java
public record ServerPort(int value) {

    public ServerPort {
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
    }

    public static ServerPort http() {
        return new ServerPort(80);
    }

    public static ServerPort https() {
        return new ServerPort(443);
    }

    public static ServerPort of(int value) {
        return new ServerPort(value);
    }
}
```

Usage:

```java
ServerPort web = ServerPort.http();
ServerPort secureWeb = ServerPort.https();
ServerPort custom = ServerPort.of(8443);
```

The names `http()` and `https()` express business meaning more clearly than `new ServerPort(80)` or `new ServerPort(443)`.

Avoid factories named `default()` or `empty()` if the concept of default/empty is ambiguous in the domain. Names should help callers understand what the created value represents.

## 9. Factory Methods with Collections: `copyOf`

When a record stores a collection, a `copyOf` factory can clearly express that input data is captured as a copy that cannot be modified via ordinary collection APIs.

```java
import java.util.List;
import java.util.Objects;

public record Labels(List<String> values) {

    public Labels {
        values = List.copyOf(
                Objects.requireNonNull(values, "values")
        );
    }

    public static Labels copyOf(Iterable<String> source) {
        Objects.requireNonNull(source, "source");

        java.util.ArrayList<String> copy = new java.util.ArrayList<>();
        for (String value : source) {
            copy.add(value);
        }

        return new Labels(copy);
    }

    public static Labels empty() {
        return new Labels(List.of());
    }
}
```

Usage:

```java
Labels labels = Labels.copyOf(List.of("java", "record"));
Labels none = Labels.empty();
```

The canonical constructor still uses `List.copyOf` to protect every construction path, including `new Labels(mutableList)`. The `copyOf` factory widens the source type to `Iterable`, copies the elements, and creates the record. `empty` expresses the state with no labels.

`List.copyOf` produces an unmodifiable list and rejects null elements. This is a shallow structural copy; if elements are mutable objects, their internal state can still change. If deep immutability is needed, additional design for the element types is required.

## 10. Factory Methods Can Return an Interface or Abstract Type

A static factory method does not have to return the exact record type declaring it. It can return an interface or supertype that the record implements. If the interface is part of the public API, declare it in its own file:

```java
// File: Identifier.java
public interface Identifier {
    String value();
}
```

The record implements the interface and provides a factory returning the abstraction:

```java
// File: UserId.java
import java.util.Objects;

public record UserId(String value) implements Identifier {

    public UserId {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value is required");
        }
    }

    public static Identifier from(String raw) {
        return new UserId(raw);
    }
}
```

Callers can depend on the `Identifier` contract:

```java
Identifier id = UserId.from("U-100");
System.out.println(id.value());
```

This is useful when an API wants to return an abstraction rather than tying callers to the implementation type. However, `UserId` is still a public record and its public canonical constructor can still be called directly. Returning an interface does not automatically hide or lock the record's constructor.

## 11. Important Limitation: Factories Do Not Force Callers to Use Factories

A `public record` must have a canonical constructor with access at least as broad as the record itself. Thus, a public record cannot use a `private` canonical constructor to force all callers through static factories.

Example:

```java
public record UserId(String value) {

    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
    }

    public static UserId guest() {
        return new UserId("guest");
    }
}
```

Both can be called:

```java
UserId a = UserId.guest();
UserId b = new UserId("admin");
```

The `guest()` factory provides a named, meaningful way to create an instance. It does not prevent callers from invoking the canonical constructor directly.

If the design requires strict control over object creation, caching to guarantee a single instance, or forcing every creation through a custom workflow, an ordinary class with appropriately scoped constructors may be a better choice. Records fit when a value-data model and public canonical construction are acceptable.

## 12. Distinguishing Static Factory Methods from the Factory Method Pattern

These two terms are easily confused:

- **Static factory method:** a static method that returns an object, e.g. `UserId.parse(text)`.
- **Factory Method pattern:** an object-oriented design pattern where product creation is delegated to methods that subclasses can implement or vary according to class structure.

This lesson covers static factory methods as a Java API design technique. You do not need to create separate factory class hierarchies or apply the Factory Method pattern just to construct a record.

A static factory method is usually sufficient when:

- Creation only needs input conversion or validation.
- Creation variants have clear names.
- There is no need for a family of product classes or complex implementation-swapping mechanics.

## 13. Comparing Constructors, Overloads, and Static Factories

| Criterion | Direct constructor | Overloaded constructor | Named static factory |
| --- | --- | --- | --- |
| Call syntax | `new UserId(value)` | `new UserId(id)` | `UserId.from(id)` |
| Expressive name | Only uses record name | Still uses record name | Has its own domain name |
| Distinguishing two creations with same param types | Cannot differ only by meaning | Cannot share signature | Can use two distinct names |
| Default values | Can pass in overload | Fits simple defaults | Can be named e.g. `defaults()` |
| Input conversion | Done in constructor | Usually delegates to canonical | Done before calling constructor |
| Return an interface | No | No | Yes |
| Restricting public record's canonical constructor | No | No | No; factory does not lock `new` |

Example of two different meanings with the same input types:

```java
DateRange.closed(start, end);
DateRange.halfOpen(start, end);
```

With constructors, both would share the signature `DateRange(LocalDate, LocalDate)` and cannot be declared simultaneously. Factory methods resolve this with meaningful names.

## 14. Principles for Designing Good Factory Methods

A good factory method should have these traits:

1. **Intent-revealing names:** `parse` for text, `from` for conversion, `of` for values already in target form, or specific domain names.
2. **Clear input contract:** specify whether null is accepted, format, value range, and normalization policy.
3. **Do not duplicate shared invariants:** the canonical constructor remains the guardian of the record's final state.
4. **No surprises:** the factory does not silently drop information or return a state inconsistent with its name.
5. **Keep the count reasonable:** add factories only when there is a distinct creation meaning.
6. **Testable:** verify stored components, exceptions, and boundary values.

Avoid creating multiple factory names just to call the same constructor with no difference in contract or intent. An API with too many similar options becomes harder to learn and maintain.

## 15. Testing Factory Methods

Tests should verify that the factory populates the expected components and that the canonical constructor still applies validation.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ServerPortTest {

    @Test
    void namedFactoriesUseExpectedPorts() {
        assertEquals(80, ServerPort.http().value());
        assertEquals(443, ServerPort.https().value());
    }

    @Test
    void customFactoryUsesCanonicalValidation() {
        assertEquals(8443, ServerPort.of(8443).value());

        assertThrows(
                IllegalArgumentException.class,
                () -> ServerPort.of(0)
        );
    }
}
```

For `DateRange`, check:

- `closed(start, end)` preserves both endpoints.
- `singleDay(date)` creates a range where start equals end.
- `today(Clock)` yields predictable results when given a fixed clock.
- Null dates or start after end are rejected by the canonical constructor.

For `parse` or `from` factories, also test malformed formats, null inputs, and conversion edge cases. Do not only check that the factory returns an object; check that accessors reflect the normalized data.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Naming a complex parsing factory `of` | Call-site intent is unclear. | Use `parse` when handling textual syntax. |
| Factory validates inputs while canonical constructor does not | Callers can bypass the factory and call `new` directly. | Put shared invariants in the canonical constructor. |
| Duplicating all validation in every factory | Rules easily diverge when changed. | Validate only source-specific conditions; delegate to canonical constructor. |
| Thinking a factory locks a public constructor | Callers can still call the canonical constructor. | Use an ordinary class if instantiation control is required. |
| Creating too many factories with identical meaning | API is hard to learn and maintain. | Keep factories with clearly distinct contracts. |
| Using names that hide data rules | Callers must read the implementation to understand behavior. | Name after the source or domain intent. |
| Factory silently rounds or discards data | Results can be surprising. | Document conversion policy and test boundaries. |
| Confusing static factory methods with the Factory Method pattern | Leads to unnecessary factory class designs. | Use simple static factories when only creating records. |

## 17. Practice Exercises

### Exercise 1: Choose factory names

A record `Version` has components `major`, `minor`, and `patch`. You need:

- Create from three existing integers: what name fits?
- Convert from a string such as `"1.2.3"`: what name fits?
- Create the initial version of an application: what name fits?

**Suggested answers:**

- `Version.of(1, 2, 3)` for components already in target form.
- `Version.parse("1.2.3")` for text input needing parsing.
- `Version.initial()` or `Version.firstRelease()` if that is a clearly defined domain concept.

### Exercise 2: Write named factories

Given `record ServerPort(int value)` with range 1 to 65535, write factories `http()`, `https()`, and `of(int value)`.

**Reference answer:**

```java
public record ServerPort(int value) {
    public ServerPort {
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
    }

    public static ServerPort http() {
        return new ServerPort(80);
    }

    public static ServerPort https() {
        return new ServerPort(443);
    }

    public static ServerPort of(int value) {
        return new ServerPort(value);
    }
}
```

### Exercise 3: Why must validation live in the canonical constructor?

A record has a factory `of(String value)` that checks null, but the canonical constructor checks nothing. Another caller invokes `new MyValue(null)`.

**Answer:** Invalid instances can still be created via the direct constructor. Place shared invariants in the canonical constructor so both the factory and `new` go through the same checks.

### Exercise 4: Can a factory lock down a constructor?

For `public record UserId(String value)`, does declaring `public static UserId of(String value)` force all callers to use `UserId.of(value)`?

**Answer:** No. A public record must have a canonical constructor accessible at least as broadly as the record. A factory provides a named call option, but cannot make the canonical constructor private.

## Key Takeaways

Static factory methods help records express multiple domain-meaningful creation paths through clear names like `of`, `from`, `parse`, `copyOf`, or specific domain terms. Factories can convert inputs, provide defaults, and return abstractions. Keep shared invariants in the canonical constructor so every creation path is protected. For a public record, a factory cannot hide the canonical constructor; if instantiation control is required, consider an ordinary class.

## References

- [Java Language Specification — Java SE 16, `8.10` Record Classes](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10).
- [Java Language Specification — Java SE 26, `8.10` Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [Java API — LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html).
- [Java API — Clock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/Clock.html).
- [Effective Java, Item 1 — Consider static factory methods instead of constructors](https://www.oreilly.com/library/view/effective-java/9780134686097/).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
