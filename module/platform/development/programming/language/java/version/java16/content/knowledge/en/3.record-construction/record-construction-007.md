# Why Component Fields Cannot Be Directly Assigned in a Compact Constructor

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements that remain useful in modern Java, especially `record`. This lesson explains the language rule forbidding direct assignment to component fields inside a compact constructor and the proper way to validate or transform data.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish implicit parameters from component fields in a compact canonical constructor.
- Identify valid parameter assignments versus forbidden field assignments.
- Explain why the compiler defers component field assignment until after the constructor body.
- Fix `this.x = ...` errors by reassigning the implicit parameter instead.
- Choose a full canonical constructor when you need manual control over field assignments.
- Avoid reading component fields before they are initialized and avoid exposing `this` prematurely.

## 1. Two Different Things: Parameters and Component Fields

Consider the record:

```java
public record Point(int x, int y) {}
```

From the record header, Java provides two component fields `private final int x` and `private final int y`, along with the accessors `x()` and `y()`. The record also has a canonical constructor corresponding to both components.

When writing a compact constructor:

```java
public record Point(int x, int y) {
    public Point {
        // x and y can be used here.
    }
}
```

The names `x` and `y` inside the compact constructor body are **implicit parameters** derived from the header. They are constructor parameter variables, not fields of the object.

Meanwhile:

- `x` is the implicit parameter.
- `this.x` is the component field of the current object.
- `y` is the implicit parameter.
- `this.y` is the component field of the current object.

This distinction is fundamental to understanding data assignment rules in a compact constructor.

## 2. Why Is Assigning to a Field Forbidden?

The following code is invalid:

```java
// WRONG: cannot directly assign component fields in a compact constructor.
public record Point(int x, int y) {
    public Point {
        this.x = x;
        this.y = y;
    }
}
```

The compiler reports an error because **a compact constructor body must not contain an assignment to any field corresponding to a record component**. This applies whether you assign the initial value, a normalized value, or a constant value.

The following example is also wrong:

```java
public record Score(int value) {
    public Score {
        this.value = Math.max(0, value);
    }
}
```

You cannot use `this.value = ...` to change how the value is stored in a compact constructor. This rule is part of the semantics of compact constructors, not an IDE-specific limitation or a style convention.

## 3. Reason: The Compiler Is Responsible for Assigning Fields After the Body

A compact constructor has a well-defined initialization mechanism:

1. The implicit parameters receive values from the constructor call arguments.
2. The compact constructor body runs, allowing validation and parameter reassignment.
3. If the body completes normally, the compiler automatically assigns each parameter's final value to its corresponding component field, in the header's component order.

Example:

```java
public record Score(int value) {
    public Score {
        value = Math.max(0, value);
    }
}
```

When calling `new Score(-5)`:

- Parameter `value` initially receives `-5`.
- `Math.max(0, value)` returns `0`.
- `value = ...` reassigns the parameter to `0`.
- The constructor body completes normally.
- The compiler assigns the final value `0` to the field `this.value`.

Result:

```java
Score score = new Score(-5);

System.out.println(score.value()); // 0
```

You can visualize the implicit assignment performed by the compiler like this:

```java
// Semantic illustration after the compact constructor body runs.
// Do not copy this assignment into the compact constructor body.
this.value = value;
```

With a multi-component record, the compiler assigns each final parameter to its corresponding field in declaration order. You neither need to write nor are allowed to write those assignments inside the compact constructor.

## 4. The Right Way: Reassign the Implicit Parameter

Instead of assigning the field, modify the implicit parameter. The parameter's final value will be saved into the component field by the compiler.

Coordinate normalization example:

```java
public record Coordinate(int x, int y) {
    public Coordinate {
        x = Math.max(0, x);
        y = Math.max(0, y);
    }
}
```

Both assignments are valid because they mutate parameter variables `x` and `y`, without touching the fields directly.

Usage:

```java
Coordinate point = new Coordinate(-10, 25);

System.out.println(point.x()); // 0
System.out.println(point.y()); // 25
```

The following table summarizes the difference:

| Statement in compact constructor | Target affected | Valid? |
| --- | --- | --- |
| `x = Math.max(0, x);` | Implicit parameter `x` | Yes |
| `this.x = Math.max(0, x);` | Component field `this.x` | No |
| `int normalized = x + 1;` | Creates a local variable | Yes |
| `x = normalized;` | Implicit parameter `x` | Yes |
| `this.x = normalized;` | Component field `this.x` | No |

Look closely at the left-hand side of the assignment. If the left-hand side is an unqualified parameter name without `this`, it is parameter reassignment. If the left-hand side is `this.component`, it is a field assignment and is forbidden in a compact constructor.

## 5. Omitting `this` Does Not Mean Field Assignment

Because parameter names match field names, an unqualified name inside a compact constructor body refers to the implicit parameter.

Example:

```java
public record Label(String value) {
    public Label {
        value = value.strip();
    }
}
```

The statement `value = value.strip()` can be read as:

- The right-hand side `value.strip()` uses the current parameter `value`.
- The left-hand side `value` is also the parameter `value`.
- The parameter is updated with the stripped string.
- Afterward, the compiler uses the final parameter value to initialize the field.

If you write `this.value`, you are explicitly referring to the object's field. Because fields have not been assigned while the constructor body is running, treating a field as if it already held the input value is wrong under the initialization model; direct assignment is also forbidden by the language.

Do not rely on variable names for ambiguous reasoning. When transforming data, use the parameters or a clearly named local variable.

## 6. Example: Null Check and String Normalization

A common example is rejecting null, stripping whitespace, and checking the string after normalization:

```java
import java.util.Objects;

public record UserName(String value) {
    public UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

An invalid approach beginners often try:

```java
// WRONG: cannot directly assign a component field.
import java.util.Objects;

public record UserName(String value) {
    public UserName {
        String normalized =
                Objects.requireNonNull(value, "value").strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }

        this.value = normalized;
    }
}
```

The fix is to place the normalized value back into the implicit parameter:

```java
import java.util.Objects;

public record UserName(String value) {
    public UserName {
        String normalized =
                Objects.requireNonNull(value, "value").strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }

        value = normalized;
    }
}
```

In a compact constructor, the compiler uses the final `value` to assign the field. The local variable `normalized` only assists processing; it is not the record component's storage location.

## 7. You Cannot Assign the Field and Then Reassign the Parameter to Fix It

Another invalid pattern is doing both field assignment and parameter reassignment:

```java
// WRONG: field assignment is still forbidden.
public record Quantity(int value) {
    public Quantity {
        this.value = value;
        value = Math.max(0, value);
    }
}
```

Reassigning the parameter on a later line does not make the earlier field assignment valid. The compiler enforces the prohibition on component field assignments across the entire compact constructor body.

Simply write:

```java
public record Quantity(int value) {
    public Quantity {
        value = Math.max(0, value);
    }
}
```

No manual field assignment step needs to be added.

## 8. Do Not Read Component Fields Before the Compiler Assigns Them

Component fields are assigned after the compact constructor body finishes normally. Therefore, inside the constructor body, use the implicit parameters to read both raw and normalized values.

Recommended code:

```java
public record Range(int min, int max) {
    public Range {
        if (min > max) {
            throw new IllegalArgumentException("min must not exceed max");
        }

        min = Math.max(0, min);
        max = Math.max(0, max);
    }
}
```

Do not rely on `this.min` or `this.max` as if they were already initialized from the parameters. Component fields have not been assigned by the compiler while the compact constructor body is executing; reading an uninitialized `final` field also violates Java's definite assignment rules.

When comparing two components, compare the implicit parameters:

```java
public record DateRange(
        java.time.LocalDate start,
        java.time.LocalDate end
) {
    public DateRange {
        java.util.Objects.requireNonNull(start, "start");
        java.util.Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException("start must not be after end");
        }
    }
}
```

`start` and `end` in the comparison are the implicit parameters. There is no need to access `this.start` or `this.end`.

## 9. If You Need to Assign Fields Manually, Use a Full Canonical Constructor

Java has another canonical constructor form with an explicit parameter list. In this form, you **are allowed and required to assign** the component fields yourself.

Example:

```java
public record Coordinate(int x, int y) {
    public Coordinate(int x, int y) {
        this.x = Math.max(0, x);
        this.y = Math.max(0, y);
    }
}
```

Here, `this.x = ...` and `this.y = ...` are valid because this is a full canonical constructor, not a compact constructor.

Distinguish the two approaches:

```java
// Compact canonical: reassign parameters, compiler assigns fields.
public record Coordinate(int x, int y) {
    public Coordinate {
        x = Math.max(0, x);
        y = Math.max(0, y);
    }
}
```

```java
// Full canonical: manually assign fields.
public record Coordinate(int x, int y) {
    public Coordinate(int x, int y) {
        this.x = Math.max(0, x);
        this.y = Math.max(0, y);
    }
}
```

These are two alternative versions; do not declare both in the same record because both are canonical constructors.

| Criterion | Compact canonical | Full canonical |
| --- | --- | --- |
| Parameter list | Derived from record header | Explicitly declared |
| Normalization | Reassign parameter | Assign processed value to field |
| Field assignment | Compiler assigns after constructor body | Author assigns manually |
| Can you write `this.component = ...`? | No | Yes |
| Best suited | Concise validation and normalization | Need explicit control over each field assignment |

## 10. Overloaded Constructors Can Still Delegate via this(...)

If an alternative way of constructing the record is needed, a record can have overloaded constructors. An overloaded constructor is not a compact canonical constructor and can call the canonical constructor via `this(...)`.

```java
public record UserName(String value) {
    public UserName {
        value = java.util.Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }

    public UserName() {
        this("guest");
    }
}
```

Calling `new UserName()` goes through the no-arg constructor, then delegates to the canonical constructor `UserName(String value)`. Validation and normalization rules remain centralized in the canonical constructor.

Do not confuse this rule with compact constructors: a `this(...)` call cannot be placed inside a compact constructor body.

## 11. What Happens If a Compact Constructor Throws an Exception?

The compiler performs the implicit field assignments only when the compact constructor body completes normally. If the body throws an exception, construction does not produce a valid record instance.

```java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }

        value = Math.max(1, value);
    }
}
```

- `new PositiveQuantity(5)`: check succeeds, parameter stays 5, compiler assigns the field after the constructor body.
- `new PositiveQuantity(0)`: throws an exception right at the check, no implicit field assignment happens.
- There is no need to assign fields before throwing an exception; the instance is not returned to the caller.

This is also why validation belongs in the canonical constructor: no valid object is created if data violates the constraints.

## 12. Avoid Exposing `this` Before Component Fields Are Assigned

Inside a compact constructor body, component fields have not yet been assigned their final parameter values. Therefore, avoid passing `this` to a callback, registering it with a listener, or storing it in an external structure before the constructor finishes.

Unsafe idea example:

```java
// Avoid: the object could be observed before component fields are assigned.
public record EventConfig(String name) {
    public EventConfig {
        EventRegistry.register(this);
        name = name.strip();
    }
}
```

If `register` retains or publishes the object immediately, other code could observe the object before initialization completes. Avoid escaping `this` inside a constructor; publish the object only after record creation finishes.

## 13. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| `this.x = x;` in a compact constructor | Direct assignment to component fields is forbidden. | Reassign parameter `x = ...`. |
| `this.x = normalize(x);` | Even with a normalized value, it is still a field assignment. | Write `x = normalize(x);`. |
| Assigning the field then reassigning the parameter | The field assignment already breaks the rule; the next line does not fix it. | Modify only the parameter. |
| Using field `this.x` to process input | The field has not been assigned while the body is running. | Use the implicit parameter `x`. |
| Thinking omitting `this` always assigns a field | Component names in a compact constructor body are implicit parameters. | Clearly distinguish parameter names from fields. |
| Declaring a compact constructor and adding trailing field assignments | The compiler is already responsible for assigning fields. | Remove the field assignments. |
| Using a compact constructor while needing manual field control | Compact constructors do not allow that. | Choose a full canonical constructor. |
| Passing `this` out before the constructor finishes | The object could be observed before fields are assigned. | Publish the object only after initialization finishes. |

## 14. Testing Normalization Behavior

A useful test should verify the value returned by the accessor after initialization, confirming that parameters were normalized properly before the compiler assigned the fields.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class QuantityTest {

    @Test
    void clampsNegativeInputToZero() {
        Quantity quantity = new Quantity(-5);

        assertEquals(0, quantity.value());
    }

    @Test
    void preservesPositiveInput() {
        Quantity quantity = new Quantity(8);

        assertEquals(8, quantity.value());
    }
}
```

If the constructor rejects invalid data instead of normalizing it, write tests verifying the appropriate exception:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class PositiveQuantityTest {

    @Test
    void rejectsZero() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new PositiveQuantity(0)
        );
    }
}
```

Tests should cover:

- Inputs requiring normalization.
- Inputs already in normalized form.
- Boundary and out-of-bounds values.
- Null for required components.
- Inter-component relationships.
- Exceptions when validation fails.
- Overloaded constructors delegating to the canonical constructor.

## 15. Practice Exercises

### Exercise 1: Fix the compact constructor

The following code is invalid. Fix it so negative values become 0:

```java
public record Stock(int count) {
    public Stock {
        this.count = Math.max(0, count);
    }
}
```

**Answer:**

```java
public record Stock(int count) {
    public Stock {
        count = Math.max(0, count);
    }
}
```

The implicit parameter `count` is reassigned. The compiler automatically assigns the final value to `this.count` after the constructor body completes normally.

### Exercise 2: Choose the valid statement

Inside the compact constructor of `record Distance(int meters)`, which statement is valid?

- A. `this.meters = Math.max(0, meters);`
- B. `meters = Math.max(0, meters);`
- C. `this.meters++;`

**Answer:** B. A and C directly modify the component field, whereas B only changes the implicit parameter.

### Exercise 3: When is the field assigned?

Given the compact constructor:

```java
public record Tag(String value) {
    public Tag {
        value = value.strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("empty");
        }
    }
}
```

**Answer:** The field `this.value` is assigned by the compiler after the constructor body completes normally. If `value` is empty and an exception is thrown, the implicit assignment does not occur.

### Exercise 4: When to use the full canonical form?

You need to write a constructor with multiple explicit field assignments using custom logic and want exact control over what value each field receives.

**Answer:** Choose the full canonical constructor, declare a parameter list matching the record header, and manually assign every `final` field exactly once along all execution paths that complete normally.

## Key Takeaways

A compact constructor forbids directly assigning component fields because the compiler is responsible for initializing those fields after the constructor body completes normally. Inside the body, component names refer to implicit parameters; validate and reassign the parameters to adjust the values to be stored. If you want to write `this.component = ...`, use a full canonical constructor. Understanding the boundary between parameters and fields prevents compilation errors, keeps record data consistent, and clarifies initialization timing.

## References

- [Java Language Specification — `8.10.4.2, Compact Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.2).
- [Java Language Specification — `8.10.3, Record Members](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
