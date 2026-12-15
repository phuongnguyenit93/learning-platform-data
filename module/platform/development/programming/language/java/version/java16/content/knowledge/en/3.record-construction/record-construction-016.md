# Verifying That Every Creation Path Preserves Record Invariants

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record` and how to apply it reliably in API design. This lesson focuses on verifying that every supported record creation path passes through the canonical constructor and upholds the same set of invariants.

## Learning Objectives

After this lesson, you will be able to:

- Explain record invariants and the role of the canonical constructor.
- Distinguish explicit canonical constructors, compact constructors, and compiler-generated constructors.
- Verify that secondary constructors always delegate to another constructor of the same record via `this(...)`.
- Design static factories to convert inputs while preserving shared validation.
- Understand how reflection and Java Serialization instantiate records.
- Write tests confirming that both valid and invalid creation paths uphold invariants.
- Distinguish construction-time invariants from subsequent state changes caused by mutable components.

## 1. What Is a Record Invariant?

An **invariant** is the set of conditions an object must satisfy to be considered valid. For a record, invariants typically involve:

- Each component's value range.
- Required reference components being non-null.
- Relationships across multiple components.
- Data normalization rules before storage.
- Defensively copied collection or data structures.

For example, a record representing a percentage may require values between 0 and 100:

```java
public record Percentage(int value) {

    public Percentage {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException(
                    "value must be between 0 and 100"
            );
        }
    }
}
```

Once constructed successfully, every `Percentage` instance must have `value` within the valid range. This condition is the record's invariant.

If validation lived only inside a static factory while the canonical constructor checked nothing, callers could still create invalid data via `new Percentage(...)`. Therefore, establish a single shared guard for all creation paths.

## 2. The Canonical Constructor Is the Shared Invariant Guard

The canonical constructor has a parameter list corresponding to every component in the record header. All components are initialized through this constructor.

There are two ways to declare a canonical constructor:

- **Compact constructor:** write validation or normalization without redeclaring the parameter list and without assigning directly to fields.
- **Explicit canonical constructor:** declare the full parameter list and assign values to each component field.

Compact constructor example:

```java
import java.util.Objects;

public record UserName(String value) {

    public UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }
    }
}
```

The compiler assigns the parameters to component fields after the compact constructor finishes normally. If validation throws an exception, no object is successfully created.

The same contract can be written using an explicit canonical constructor:

```java
import java.util.Objects;

public record UserName(String value) {

    public UserName(String value) {
        String normalized = Objects.requireNonNull(
                value, "value"
        ).strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                    "value must not be blank"
            );
        }

        this.value = normalized;
    }
}
```

Both approaches enforce the same invariant. Choose whichever is easier to read and avoid maintaining two separate validation sets for the same record.

### Compiler-generated canonical constructor

If no constructor is declared, the compiler generates a canonical constructor that simply assigns the corresponding components. It does not add domain rules automatically.

Example:

```java
public record Percentage(int value) {}
```

This declaration allows `new Percentage(-1)` because there is no range validation. If a record has invariants, declare a compact or explicit canonical constructor to enforce them.

## 3. Direct Creation Path via `new`

The baseline creation path is invoking the canonical constructor directly:

```java
Percentage valid = new Percentage(75);
Percentage invalid = new Percentage(150);
```

The first line creates the record successfully; the second throws `IllegalArgumentException`.

Tests must verify both behaviors:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PercentageTest {

    @Test
    void acceptsValueInsideRange() {
        Percentage percentage = new Percentage(75);

        assertEquals(75, percentage.value());
    }

    @Test
    void rejectsValueOutsideRange() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Percentage(150)
        );
    }
}
```

This is the foundational invariant test. Other creation paths must be checked to ensure they do not bypass or alter this rule.

## 4. Secondary Constructors Must Delegate Within the Same Record

A record may declare secondary constructors to provide defaults or accept alternative input forms.

A non-canonical constructor must invoke another constructor of the same record via `this(...)`. The delegation chain must ultimately reach the canonical constructor.

In Java 16 through Java 24, the `this(...)` call had to be the first statement in the constructor body. Starting in Java 25, Flexible Constructor Bodies (JEP 513) permits a restricted prologue before this call. The delegation rule for secondary record constructors remains intact: it must invoke another constructor of the same record and the chain must terminate at the canonical constructor. Examples in this lesson place `this(...)` first for Java 16 compatibility and to keep the delegation path clear.

Example:

```java
import java.util.Objects;

public record RetryPolicy(int maxAttempts, String name) {

    public RetryPolicy {
        name = Objects.requireNonNull(name, "name").strip();

        if (maxAttempts < 1 || maxAttempts > 10) {
            throw new IllegalArgumentException(
                    "maxAttempts must be between 1 and 10"
            );
        }

        if (name.isEmpty()) {
            throw new IllegalArgumentException(
                    "name must not be blank"
            );
        }
    }

    public RetryPolicy(int maxAttempts) {
        this(maxAttempts, "default");
    }

    public RetryPolicy() {
        this(3);
    }
}
```

Initialization flow:

1. `new RetryPolicy()` invokes the no-arg constructor.
2. The no-arg constructor calls `this(3)`.
3. The one-arg constructor calls `this(maxAttempts, "default")`.
4. The canonical constructor validates both components and completes initialization.

No secondary constructor assigns fields itself or skips shared validation.

### The delegation chain must terminate at the canonical constructor

Two secondary constructors must not invoke each other in a cycle. The snippet below does not compile because the two constructors call each other and have no path to the canonical constructor:

```java
public record RetryPolicy(int maxAttempts, String name) {

    public RetryPolicy(int maxAttempts) {
        this("default");
    }

    public RetryPolicy(String name) {
        this(3);
    }
}
```

Design every delegation path so that it ultimately reaches the canonical constructor without cycles.

## 5. Converting Inputs in Secondary Constructors

A secondary constructor can accept a different input type than the component and convert it before delegating. With Java 16-compatible syntax, the `this(...)` call sits at the start of the constructor body.

Example:

```java
import java.util.Locale;
import java.util.Objects;

public record UserId(String value) {

    public UserId {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("U-[1-9][0-9]*")) {
            throw new IllegalArgumentException(
                    "value must match U-<positive-number>"
            );
        }
    }

    public UserId(long numericId) {
        this(fromNumericId(numericId));
    }

    private static String fromNumericId(long numericId) {
        if (numericId <= 0) {
            throw new IllegalArgumentException(
                    "numericId must be positive"
            );
        }

        return "U-" + numericId;
    }
}
```

The constructor taking `long` converts the input into a string using a `static` helper and delegates to the canonical constructor. The canonical constructor continues normalizing and validating the final format.

The helper may check rules specific to the source type, yet the component invariant should still be protected in the canonical constructor. That way, `new UserId("invalid")` is rejected just like `new UserId(0L)`.

Do not access instance state before constructor delegation. In a secondary constructor, perform conversion before `this(...)` via expressions or an appropriate static helper call.

## 6. Static Factories Must Also Go Through the Canonical Constructor

Static factories give meaningful names to creation modes, such as `of`, `parse`, `from`, or domain terms. When creating a new instance, a factory calls a record constructor; if a factory returns an existing instance, that instance must also originate from an invariant-enforcing creation path.

Extended `UserId` example:

```java
import java.util.Locale;
import java.util.Objects;

public record UserId(String value) {

    public UserId {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("U-[1-9][0-9]*")) {
            throw new IllegalArgumentException(
                    "value must match U-<positive-number>"
            );
        }
    }

    public UserId(long numericId) {
        this(fromNumericId(numericId));
    }

    private static String fromNumericId(long numericId) {
        if (numericId <= 0) {
            throw new IllegalArgumentException(
                    "numericId must be positive"
            );
        }
        return "U-" + numericId;
    }

    public static UserId of(String value) {
        return new UserId(value);
    }

    public static UserId parse(String text) {
        text = Objects.requireNonNull(text, "text").strip();

        String prefix = "user:";
        if (!text.startsWith(prefix)) {
            throw new IllegalArgumentException(
                    "text must start with user:"
            );
        }

        return new UserId(text.substring(prefix.length()));
    }
}
```

Creation paths:

```java
UserId direct = new UserId("u-42");
UserId converted = new UserId(42L);
UserId named = UserId.of("U-42");
UserId parsed = UserId.parse("user:u-42");
```

All four paths terminate at the canonical constructor. The result normalizes to `U-42` and must satisfy the same format pattern.

Factories should not duplicate all shared validation and skip the constructor. When a factory creates a record with `new UserId(...)`, the canonical constructor remains the guardian of the final state.

## 7. Testing All Valid and Invalid Creation Paths

A test suite should enumerate the creation paths supported by the public API and verify that they all uphold the invariant.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class UserIdTest {

    @Test
    void allCreationPathsProduceNormalizedValue() {
        assertEquals("U-42", new UserId("u-42").value());
        assertEquals("U-42", new UserId(42L).value());
        assertEquals("U-42", UserId.of(" U-42 ").value());
        assertEquals("U-42", UserId.parse("user:u-42").value());
    }

    @Test
    void allCreationPathsRejectInvalidValues() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new UserId("invalid")
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> new UserId(0L)
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> UserId.of("invalid")
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> UserId.parse("user:invalid")
        );
    }

    @Test
    void rejectsNullAtRequiredReferenceBoundaries() {
        assertThrows(
                NullPointerException.class,
                () -> new UserId((String) null)
        );

        assertThrows(
                NullPointerException.class,
                () -> UserId.parse(null)
        );
    }
}
```

The tests inspect outcomes through public accessors. They do not depend on how the compiler stores components or internal variable names.

If a factory has its own syntax rule, test that rule separately. For example, `parse` must reject text missing the `user:` prefix, while `of` accepts the component form directly. Source-specific rules do not replace final validation in the canonical constructor.

## 8. Reflection Still Invokes the Record Constructor

Reflection can obtain a constructor and call `newInstance(...)`. That is still a Java constructor invocation, so the canonical constructor runs validation just as with a direct `new` call.

Example:

```java
import java.lang.reflect.Constructor;

Constructor<UserId> constructor =
        UserId.class.getDeclaredConstructor(String.class);

UserId id = constructor.newInstance("u-42");
```

If the canonical constructor throws an exception when invoked reflectively, reflection wraps the thrown exception in `InvocationTargetException`. Callers inspect `getCause()` to see the root cause.

Test example:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;

import org.junit.jupiter.api.Test;

class UserIdReflectionTest {

    @Test
    void reflectiveConstructionStillRunsCanonicalValidation()
            throws NoSuchMethodException {

        Constructor<UserId> constructor =
                UserId.class.getDeclaredConstructor(String.class);

        InvocationTargetException exception = assertThrows(
                InvocationTargetException.class,
                () -> constructor.newInstance("invalid")
        );

        assertInstanceOf(
                IllegalArgumentException.class,
                exception.getCause()
        );
    }
}
```

Reflection is not a backdoor to bypass the canonical constructor. Constructor accessibility still obeys Java access control and module encapsulation rules.

## 9. Java Serialization of Records Also Invokes the Canonical Constructor

Records can implement `Serializable`. When a record is restored from an object stream, Java Serialization uses the canonical constructor to instantiate the object, passing the deserialized component values to that constructor.

This ensures invariants are checked during deserialization, using the exact same guard as normal construction.

Example:

```java
import java.io.Serializable;
import java.util.Objects;

public record CustomerCode(String value) implements Serializable {

    public CustomerCode {
        value = Objects.requireNonNull(value, "value").strip();

        if (!value.matches("CUS-[0-9]{4}")) {
            throw new IllegalArgumentException(
                    "value must match CUS- followed by four digits"
            );
        }
    }
}
```

Round-trip test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

import org.junit.jupiter.api.Test;

class CustomerCodeSerializationTest {

    @Test
    void restoresRecordThroughSerialization() throws Exception {
        CustomerCode original = new CustomerCode(" CUS-0042 ");

        byte[] serialized;
        try (ByteArrayOutputStream bytes = new ByteArrayOutputStream();
             ObjectOutputStream output = new ObjectOutputStream(bytes)) {
            output.writeObject(original);
            serialized = bytes.toByteArray();
        }

        CustomerCode restored;
        try (ByteArrayInputStream bytes =
                     new ByteArrayInputStream(serialized);
             ObjectInputStream input = new ObjectInputStream(bytes)) {
            restored = (CustomerCode) input.readObject();
        }

        assertEquals("CUS-0042", restored.value());
        assertEquals(original, restored);
    }
}
```

The example confirms that a valid record is restored and preserves its normalized component value. When deserialized data violates the invariant, the canonical constructor can reject object creation.

Do not view object streams as a construction path that bypasses validation. If an application uses serialization, the canonical constructor's invariant is an essential part of the record's restoration contract.

## 10. Distinguish Creation-Time Invariants from Lifetime State

The canonical constructor guarantees valid data **at object creation time**. That is insufficient if a component references a mutable object that external code can still alter.

Example:

```java
import java.util.List;

public record PositiveNumbers(List<Integer> values) {

    public PositiveNumbers {
        if (values.stream().anyMatch(value -> value <= 0)) {
            throw new IllegalArgumentException(
                    "all values must be positive"
            );
        }
    }
}
```

This code checks for positive numbers yet stores the input list directly. After the record is created, the caller can add a negative number to the source list. Then the state observed via `values()` no longer satisfies the original invariant.

Make a defensive copy before validating:

```java
import java.util.List;
import java.util.Objects;

public record PositiveNumbers(List<Integer> values) {

    public PositiveNumbers {
        values = List.copyOf(
                Objects.requireNonNull(values, "values")
        );

        if (values.stream().anyMatch(value -> value <= 0)) {
            throw new IllegalArgumentException(
                    "all values must be positive"
            );
        }
    }
}
```

`List.copyOf` creates an unmodifiable collection and rejects null collections and null elements. Because `Integer` is immutable, this structural snapshot is enough to protect this example's invariant.

If a collection contains mutable objects, copying structure alone is insufficient. Copy elements per data policy or use immutable element types. For arrays, perform defensive copies in both the constructor and the accessor.

Therefore, distinguish two questions:

- Does the constructor reject all invalid inputs at creation time?
- After creation, can external code mutate data represented by the record and break the invariant?

A solid record design answers both.

## 11. Do Not Duplicate Shared Validation in Factories and Overloads

Checking input rules specific to a creation path makes sense, whereas duplicating the entire invariant across multiple places easily introduces drift.

Example showing why maintaining multiple versions of conditions is bad:

```java
public record PageSize(int value) {

    public PageSize {
        if (value < 1 || value > 200) {
            throw new IllegalArgumentException("invalid page size");
        }
    }

    public PageSize(String text) {
        this(Integer.parseInt(text));

        if (text.isBlank()) {
            throw new IllegalArgumentException("text is blank");
        }
    }

    public static PageSize of(int value) {
        if (value < 1 || value > 100) {
            throw new IllegalArgumentException("invalid page size");
        }
        return new PageSize(value);
    }
}
```

Factory `of` here enforces a limit of 100 while the canonical constructor permits up to 200. Two creation paths have conflicting contracts even though they construct the same record. The string constructor also checks blankness after calling `Integer.parseInt`, causing format errors to trigger before the desired message.

Separate responsibilities instead:

- The canonical constructor enforces component invariants.
- Secondary constructors convert alternative input types and delegate.
- Static factories validate source-specific syntax or semantics and call a constructor.
- Tests verify that all creation paths produce the same valid state and reject the same invalid range.

Fixed example:

```java
public record PageSize(int value) {

    public PageSize {
        if (value < 1 || value > 200) {
            throw new IllegalArgumentException(
                    "value must be between 1 and 200"
            );
        }
    }

    public PageSize(String text) {
        this(parseValue(text));
    }

    private static int parseValue(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(
                    "text must not be null or blank"
            );
        }
        return Integer.parseInt(text);
    }

    public static PageSize of(int value) {
        return new PageSize(value);
    }
}
```

In this example, `of` does not duplicate numeric range validation. The string constructor only handles input syntax before delegating. The canonical constructor still enforces the final bounds.

If the contract requires distinguishing null from blank strings, use `Objects.requireNonNull` before `isBlank` and document the corresponding exception types.

## 12. Testing with a Creation-Path Matrix

When a record has multiple creation paths, build a matrix so none are missed:

| Creation path | Valid input | Invalid input | What to verify |
| --- | --- | --- | --- |
| Direct canonical constructor | Valid component values | Null, out-of-range, invalid relationship | Invariants are enforced |
| Secondary constructor | Valid alternative input form | Invalid source value | Delegates to canonical constructor |
| Static factory | Valid source | Malformed syntax or out-of-range | Factory does not bypass shared validation |
| Reflection | Valid arguments | Constructor throws | Cause wrapped in `InvocationTargetException` |
| Serialization | Valid record restored | Restored data violates invariant | Canonical constructor invoked on deserialize |

Not every record needs every path. Include in your matrix only the paths your API actually supports. If a record does not implement `Serializable`, skip serialization tests; if no reflection API is exposed, reflection tests can be an optional check.

Each creation path needs at least one success case and one appropriate failure case. Factories with source-specific checks also need tests for those specific conditions.

## 13. Testing Secondary Constructors and Factories in Dedicated Tests

If multiple paths construct the same value, you can group calls in parameterized tests or write dedicated tests per path. Dedicated tests are often easier to read and pinpoint exactly which path failed.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PageSizeCreationTest {

    @Test
    void directConstructorUsesCanonicalInvariant() {
        assertEquals(200, new PageSize(200).value());

        assertThrows(
                IllegalArgumentException.class,
                () -> new PageSize(201)
        );
    }

    @Test
    void overloadUsesCanonicalInvariant() {
        assertEquals(20, new PageSize("20").value());

        assertThrows(
                IllegalArgumentException.class,
                () -> new PageSize("201")
        );
    }

    @Test
    void factoryUsesCanonicalInvariant() {
        assertEquals(20, PageSize.of(20).value());

        assertThrows(
                IllegalArgumentException.class,
                () -> PageSize.of(201)
        );
    }
}
```

The tests confirm all three creation paths share the same value range. If the limit changes, the canonical constructor remains the single place to update the shared rule; tests will catch any path that falls out of compliance.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Validating only inside a static factory | Callers can invoke the canonical constructor directly and create bad data. | Put shared invariants in the canonical constructor. |
| Omitting the canonical constructor when the record has invariants | Compiler only generates component-assigning constructor without business checks. | Write a compact or explicit canonical constructor. |
| Secondary constructor assigning components directly | Violates record initialization rules. | Delegate via `this(...)`. |
| Cyclic constructor call chain | No path reaches the canonical constructor and code fails to compile. | Design delegation chain to terminate at the canonical constructor. |
| Factory duplicating all validation | Rules drift across creation paths. | Factory handles source; canonical constructor guards final invariant. |
| Treating reflection as a constructor bypass | Misunderstands Java initialization behavior. | Reflective constructor invocation still calls the constructor. |
| Skipping serialization tests when a record is Serializable | Leaves the object restoration path unverified. | Confirm the canonical constructor runs during deserialization. |
| Validating at creation while keeping a mutable alias | External code can break invariants post-creation. | Use defensive copies or immutable components. |
| Testing only the direct creation path | Overloads or factories may harbor separate bugs. | Build a matrix and test every supported creation path. |
| Tests depending on internal fields or implementation | Tests break easily on refactoring. | Verify via accessors and public behavior. |

## 15. Practice Exercises

### Exercise 1: Spot the invariant bypass

A record `Percentage(int value)` has a factory validating 0 through 100, but declares no canonical constructor. Can callers create `new Percentage(150)`?

**Answer:** Yes. The default canonical constructor only assigns the component. A factory cannot block direct calls. Move validation into a compact or canonical constructor.

### Exercise 2: Complete the secondary constructor

Record `PageSize(int value)` accepts 1 through 200. Write a constructor accepting `String` and delegating to the canonical constructor.

**Reference answer:**

```java
public record PageSize(int value) {

    public PageSize {
        if (value < 1 || value > 200) {
            throw new IllegalArgumentException("invalid page size");
        }
    }

    public PageSize(String text) {
        this(parse(text));
    }

    private static int parse(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text is required");
        }
        return Integer.parseInt(text);
    }
}
```

### Exercise 3: Does a factory need to repeat validation?

Factory `PageSize.of(int value)` simply calls `new PageSize(value)`. Does it need to re-check the 1 to 200 range inside the factory?

**Answer:** No. The canonical constructor already guards the shared invariant. A factory only needs extra checks if it enforces rules specific to its input source.

### Exercise 4: Does reflection bypass the canonical constructor?

An application calls `getDeclaredConstructor(...).newInstance(...)` on a record. Does validation in the canonical constructor execute?

**Answer:** Yes. Reflection invokes the actual constructor. If the constructor throws an exception, the caller receives `InvocationTargetException` and can inspect the root cause via `getCause()`.

### Exercise 5: How does defensive copying relate to invariants?

A record checks that every element in `List<Integer>` is positive, yet stores the input list directly. After creation, the caller adds a negative number to the list. Is the invariant still preserved?

**Answer:** No. Validation was only true at creation time, while the mutable alias allowed state mutation afterward. Use `List.copyOf` before checking and storing, or choose an appropriate immutable structure.

## Key Takeaways

The canonical constructor is the shared invariant guard of a record. A canonical constructor can be compact or explicit; if omitted, the compiler generates only a component-assigning constructor. Secondary constructors must delegate via `this(...)`, while static factories should construct instances through a constructor. Reflection and Java Serialization also use the record's canonical constructor. Test every supported creation path with both valid and invalid inputs. Finally, ensure invariants hold not just at creation time: mutable components must be defensively copied or designed as immutable types.

## References

- [Java Language Specification — Java SE 26, `8.10.4` Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10.4).
- [Java Language Specification — Java SE 16, `8.10.4` Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10.4).
- [JEP 513 — Flexible Constructor Bodies (finalized in Java 25)](https://openjdk.org/jeps/513).
- [Java Object Serialization Specification — Serialization of Records](https://docs.oracle.com/en/java/javase/26/docs/specs/serialization/serial-arch.html#serialization-of-records).
- [Java API — Constructor.newInstance](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Constructor.html#newInstance(java.lang.Object...)).
- [Java API — InvocationTargetException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/InvocationTargetException.html).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
