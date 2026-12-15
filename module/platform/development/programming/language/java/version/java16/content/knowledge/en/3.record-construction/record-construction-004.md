# Compact Constructors and When the Compiler Assigns Component Fields

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements that remain useful in modern Java, including `record`. This lesson explains the exact execution order of a compact constructor and when component fields are implicitly assigned.

## Learning Objectives

After this lesson, you will be able to:

- Recognize a compact canonical constructor in a record declaration.
- Explain how a compact constructor's parameters are derived from the record header.
- Identify when the constructor body runs and when the compiler assigns component fields.
- Normalize parameters so the resulting values are stored in the corresponding fields.
- Distinguish reassigning a parameter from directly assigning a `final` field.
- Avoid errors such as manually assigning `this.component`, reading fields too early, or exposing `this` before initialization completes.
- Choose between a compact constructor and a full canonical constructor based on your needs.

## 1. What Is a Compact Constructor?

A record allows declaring its canonical constructor in two forms: a full form with an explicit parameter list and a compact form without writing a parameter list.

Example:

```java
public record ProductCode(String value) {
    public ProductCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("value is required");
        }
    }
}
```

The declaration `public ProductCode { ... }` is a **compact canonical constructor**. It is still the record's canonical constructor, but its parameter list is derived from the record header:

```java
public record ProductCode(String value) {
    // Implicit parameter: String value
    public ProductCode {
        // Constructor body
    }
}
```

In this example, the implicit parameter is `String value` because the record has one component named `value` of type `String`.

With a multi-component record:

```java
public record OrderLine(String sku, int quantity, boolean taxable) {
    public OrderLine {
        // sku, quantity, and taxable can be used here.
    }
}
```

The compact constructor has three implicit parameters, in the exact order and types of the header:

1. `String sku`
2. `int quantity`
3. `boolean taxable`

You do not rewrite the parameter list, yet you can use the parameter names in the constructor body just like normal parameter variables.

## 2. When the Compiler Assigns Component Fields

Here is the most important rule of a compact constructor:

**The compact constructor body executes first. Only when the body completes normally does the compiler perform the implicit assignments from parameters to component fields.**

Given the declaration:

```java
public record ProductCode(String value) {
    public ProductCode {
        value = value.strip();
    }
}
```

The compiler conceptually executes in this sequence:

1. Receive the argument value and initialize the implicit parameter `value`.
2. Run all statements in the compact constructor body.
3. When the body completes normally, assign the final value of the parameter to the field `this.value`.

You can visualize the compiler-added assignment as follows:

```java
// Semantic illustration; do not copy these assignment lines
// into the compact constructor body.
this.value = value;
```

With a multi-component record:

```java
public record UserProfile(String username, int age) {
    public UserProfile {
        username = username.strip();
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

The corresponding implicit assignments after the constructor body completes normally are:

```java
// Illustrates assignments performed by the compiler after the constructor body.
this.username = username;
this.age = age;
```

The implicit assignment order follows the component order in the record header: `username` first, then `age`.

This is a semantic description to help understand initialization timing. You **do not write `this.field = ...` assignments inside a compact constructor body**.

## 3. Why Can Parameters Be Normalized in a Compact Constructor?

The implicit parameters in a compact constructor are not the component fields. They are parameter variables implicitly declared from the record header. You can validate or reassign them inside the constructor body.

Example:

```java
import java.util.Locale;

public record ProductCode(String value) {
    public ProductCode {
        value = value.strip().toUpperCase(Locale.ROOT);
    }
}
```

If you call:

```java
ProductCode code = new ProductCode("  ab-123  ");

System.out.println(code.value()); // AB-123
```

The sequence is:

- Parameter `value` initially receives `"  ab-123  "`.
- The statement `value = value.strip().toUpperCase()` reassigns the parameter variable.
- When the constructor body completes normally, the compiler assigns the parameter's new value to the `this.value` field.

Therefore, the `value()` accessor returns the normalized value.

Key takeaway: **reassigning the parameter is how a compact constructor adjusts the value that will be stored in the component field**. You do not need to—and must not—write field assignments yourself.

## 4. Do Not Directly Assign Component Fields in a Compact Constructor Body

A common mistake is writing a compact constructor like a full constructor:

```java
// WRONG: compact constructors do not allow direct assignment to component fields.
public record ProductCode(String value) {
    public ProductCode {
        this.value = value.strip();
    }
}
```

`this.value = ...` is forbidden inside a compact constructor. Component fields are implicitly assigned by the compiler after the constructor body finishes normally.

The right way to write it:

```java
public record ProductCode(String value) {
    public ProductCode {
        value = value.strip();
    }
}
```

Distinguish the following:

| Statement in compact constructor | Meaning |
| --- | --- |
| `value = value.strip();` | Reassigns implicit parameter `value`; valid. |
| `this.value = value.strip();` | Directly assigns component field; invalid. |
| `String normalized = value.strip();` | Creates a local variable; valid. |
| `value = normalized;` | Puts normalized value into implicit parameter; valid. |

Do not write field assignments in a compact constructor, even when the record has multiple components.

## 5. Practical Example: Validating and Normalizing Data

A compact constructor is a great fit when you need to validate data and normalize values before storing them.

```java
import java.util.Objects;

public record Customer(String name, int age) {

    public Customer {
        name = Objects.requireNonNull(name, "name").strip();

        if (name.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

Usage:

```java
Customer customer = new Customer("  Lan  ", 30);

System.out.println(customer.name()); // Lan
System.out.println(customer.age());  // 30

// new Customer("   ", 30); // IllegalArgumentException
// new Customer("Lan", -1);  // IllegalArgumentException
// new Customer(null, 30);   // NullPointerException
```

Inside the constructor body:

- `name` is an implicit parameter, checked for null using `Objects.requireNonNull`.
- `strip()` removes leading and trailing whitespace.
- Parameter `name` is reassigned with the normalized value.
- `age` is validated without needing reassignment.
- When the constructor body finishes normally, the compiler assigns `name` and `age` to their corresponding fields.

You do not manually assign `this.name` or `this.age`.

## 6. The Body Runs First, Even With Multi-Step Processing

Statements inside a compact constructor body execute in written order. Implicit field assignments only occur after the entire constructor body finishes normally.

Example:

```java
import java.util.Locale;

public record Booking(String code, int seats) {

    public Booking {
        if (code == null) {
            throw new IllegalArgumentException("code is required");
        }

        code = code.strip();

        if (code.isEmpty()) {
            throw new IllegalArgumentException("code must not be blank");
        }

        if (seats <= 0) {
            throw new IllegalArgumentException("seats must be positive");
        }

        code = code.toUpperCase(Locale.ROOT);
    }
}
```

When calling `new Booking("  bk-01 ", 2)`:

1. Parameter `code` receives `"  bk-01 "` and `seats` receives `2`.
2. Verify `code` is not null.
3. Reassign `code` to `"bk-01"`.
4. Verify the string is not empty.
5. Verify `seats` is greater than 0.
6. Reassign `code` to `"BK-01"`.
7. Constructor body finishes.
8. Compiler assigns `this.code = code` and `this.seats = seats`.

If any check fails and the constructor throws an exception, execution never reaches the implicit field assignment step. No object is successfully created.

This allows us to place all validation rules before data is saved into component fields.

## 7. What If the Constructor Body Completes Abnormally?

Implicit assignments are performed only when the compact constructor body completes normally. If the body throws an exception, the trailing assignments do not run.

Example:

```java
public record PositiveNumber(int value) {
    public PositiveNumber {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
```

With `new PositiveNumber(10)`, the constructor body completes normally and the compiler assigns `10` to the `value` field.

With `new PositiveNumber(0)`, the constructor throws `IllegalArgumentException`. No `PositiveNumber` instance is successfully created and no implicit field assignment happens after the body.

This differs from the full constructor form, where the author must write field assignment statements explicitly. In a compact constructor, assignment happens automatically upon normal completion of the body.

## 8. Using Local Variables for Complex Logic

Not every processing step needs to reassign a parameter immediately. You can create local variables, perform multiple steps, and then assign the final result back to the implicit parameter.

```java
import java.util.Locale;
import java.util.Objects;

public record EmailAddress(String value) {

    public EmailAddress {
        String normalized = Objects.requireNonNull(value, "value")
                .strip()
                .toLowerCase(Locale.ROOT);

        if (!normalized.contains("@")) {
            throw new IllegalArgumentException("invalid email address");
        }

        value = normalized;
    }
}
```

This clearly separates:

- `normalized` as a local processing variable.
- `value` as the implicit parameter used in the final field assignment.
- Compiler assignment of `this.value` after the constructor body completes normally.

If normalization rules depend on language or locale, choose an explicit locale that matches the data contract. For technical identifiers needing stable lowercasing, you can use `toLowerCase(Locale.ROOT)`.

## 9. Reference-Type Components and Defensive Copying

Compact constructors are also useful when a record holds collections or mutable objects. Component fields are `final`, but that only fixes the reference; it does not make the referenced object immutable.

Example:

```java
import java.util.List;
import java.util.Objects;

public record SearchRequest(String query, List<String> tags) {

    public SearchRequest {
        query = Objects.requireNonNull(query, "query").strip();
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));

        if (query.isEmpty()) {
            throw new IllegalArgumentException("query is required");
        }
    }
}
```

Usage:

```java
import java.util.ArrayList;
import java.util.List;

List<String> inputTags = new ArrayList<>(List.of("java", "record"));

SearchRequest request = new SearchRequest("  compact constructor  ", inputTags);

inputTags.add("changed");

System.out.println(request.query()); // compact constructor
System.out.println(request.tags());  // [java, record]

// request.tags().add("new");
// UnsupportedOperationException
```

Here:

- `query` is normalized with `strip()`.
- `tags` is null-checked and copied with `List.copyOf`.
- Both implicit parameters hold their final values before the compiler assigns the component fields.
- Callers cannot alter the list structure stored in the record through the original list reference or the accessor.

`List.copyOf` produces a list that cannot be modified by standard list mutation methods, though it is a shallow copy. If the elements inside are mutable objects, the state of individual elements can still change. Additional design is needed if deep immutability is required.

## 10. Do Not Use Fields or Accessors as If Assignment Had Already Happened

Inside a compact constructor body, implicit parameters are the source of data for validation and normalization. Component fields are assigned only after the constructor body completes normally.

Therefore, when processing input values, use the parameters directly:

```java
public record Label(String value) {
    public Label {
        value = value.strip();

        if (value.length() > 40) {
            throw new IllegalArgumentException("label is too long");
        }
    }
}
```

Do not write logic assuming that `this.value` already holds the new value immediately after `value = value.strip()`. That statement only updates the parameter. The implicit field assignment still sits at the end of the constructor body.

Another safety principle is never to expose `this` externally or allow the object to be observed before initialization completes. For example, avoid passing `this` to a callback or registering it in a store inside the compact constructor body. At that point, the implicit component field assignments have not occurred; the receiver could observe a partially initialized object.

## 11. Syntax Restrictions of Compact Constructors

Compact constructors have their own syntax and are not arbitrary blocks. Some key rules:

- Do not declare a parameter list after the constructor name; parameters are derived from the record header.
- Do not redeclare a variable with the same name as a component inside the constructor body.
- Do not directly assign component fields with `this.component = ...`.
- Do not write explicit constructor invocation statements `this(...)` or `super(...)` inside a compact constructor body.
- Do not use a `return` statement to exit a compact constructor.
- You may throw exceptions when data is invalid; when the constructor completes abruptly, the trailing implicit field assignments do not run.

Invalid example due to `return`:

```java
// WRONG: a compact constructor must not contain a return statement.
public record Code(String value) {
    public Code {
        if (value == null) {
            return;
        }
    }
}
```

Throw an exception instead if input is invalid:

```java
public record Code(String value) {
    public Code {
        if (value == null) {
            throw new IllegalArgumentException("value is required");
        }
    }
}
```

If you need initialization control via delegation from an overloaded constructor, declare a separate overloaded constructor and call the canonical constructor with `this(...)` from that overload. Do not place that call inside the compact constructor.

## 12. Comparing Compact and Full Canonical Constructors

Both forms below are canonical constructors, but field assignment works differently:

| Criterion | Full canonical | Compact canonical |
| --- | --- | --- |
| Parameter list | Explicitly declared | Derived from the record header |
| Parameters | Parameters written in signature | Implicit parameters matching components |
| Data validation | Yes | Yes |
| Data normalization | Can assign processed value to field | Reassign implicit parameters |
| Field assignment timing | At explicit assignment statements in the body | Compiler assigns after body completes normally |
| Field assignment | Must assign all fields with `this.field = ...` | Must not manually assign fields |
| Best suited | Need explicit control over each field assignment | Mainly validating or normalizing components |

Example of the same validation goal:

```java
// Full form
public record Age(int value) {
    public Age(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("value must not be negative");
        }
        this.value = value;
    }
}
```

```java
// Compact form: used in place of the example above
public record Age(int value) {
    public Age {
        if (value < 0) {
            throw new IllegalArgumentException("value must not be negative");
        }
    }
}
```

These two declarations are alternative versions of each other. The compact form is shorter because the compiler handles field assignment after validation.

## 13. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Writing `this.value = value.strip()` | Compact constructors forbid direct component field assignment. | Reassign parameter `value = value.strip()`. |
| Assuming fields are assigned on body entry | Fields are implicitly assigned only after the body completes normally. | Use implicit parameters throughout processing. |
| Only validating parameters and thinking you forgot field assignment | Not an error; that is the automatic behavior of compact constructors. | Do not add field assignments; ensure parameters hold the desired final values. |
| Calling an accessor to get normalized values inside the body | Field assignment has not happened at that point. | Use the reassigned parameter variable. |
| Passing `this` to a callback in the constructor body | Can expose the object before component fields are assigned. | Only publish the object after construction completes. |
| Writing `return;` | Compact constructors do not allow return statements. | Let the body complete normally or throw an exception. |
| Calling `this(...)` inside a compact constructor | Compact constructors cannot contain explicit constructor invocations. | Put delegation in a separate overloaded constructor. |
| Thinking a `final List` field makes the list immutable | `final` only fixes the reference, not the collection's contents. | Use an appropriate defensive copy, e.g., `List.copyOf`. |

## 14. Practice Exercises

### Exercise 1: Determine the stored value

Given the record:

```java
public record ProductCode(String value) {
    public ProductCode {
        value = value.strip().toUpperCase();
    }
}
```

When creating:

```java
ProductCode code = new ProductCode("  ab-10  ");
```

What is the value of `code.value()`?

**Answer:** `AB-10`. The compact constructor body normalizes the `value` parameter first; afterward, the compiler assigns the parameter's final value to the field.

### Exercise 2: Fix the field assignment error

```java
public record Score(int value) {
    public Score {
        this.value = Math.max(0, value);
    }
}
```

**Answer:** Reassign the parameter instead of the field:

```java
public record Score(int value) {
    public Score {
        value = Math.max(0, value);
    }
}
```

After the constructor body finishes, the compiler assigns the adjusted value to the component field `value`.

### Exercise 3: When are fields assigned?

Given the snippet:

```java
public record UserName(String value) {
    public UserName {
        System.out.println("validate");
        value = value.strip();
        System.out.println("normalized");
    }
}
```

Which order is right?

- A. The compiler assigns the field before running `System.out.println("validate")`.
- B. The compiler assigns the field right after `value = value.strip()`.
- C. The compiler assigns the field after the entire compact constructor body completes normally.

**Answer:** C. All statements in the body execute first; the implicit field assignments happen at the end when the body completes normally.

### Exercise 4: Why can't `return` be used?

```java
record RequiredText(String value) {
    RequiredText {
        if (value == null) {
            return;
        }
    }
}
```

**Answer:** A compact constructor cannot contain a return statement. If data is invalid, throw an exception so the constructor completes abruptly and does not construct an object missing valid data.

### Exercise 5: Copying a list

Write a compact constructor for `record Tags(List<String> values)` to reject null and store an unmodifiable copy of the list.

**Reference answer:**

```java
import java.util.List;
import java.util.Objects;

public record Tags(List<String> values) {
    public Tags {
        values = List.copyOf(
                Objects.requireNonNull(values, "values")
        );
    }
}
```

The compiler will assign the copy stored in the `values` parameter to the component field after the constructor body completes normally.

## Key Takeaways

A compact constructor is a canonical constructor whose parameter list is derived from the record header. Its body runs first; you can validate and reassign the implicit parameters to normalize data. Only when the body completes normally does the compiler assign the final parameter values to the component fields in header declaration order. Therefore, do not write `this.component = ...` inside a compact constructor and do not rely on component fields as if they were already assigned inside the body. If validation fails, throw an exception; the implicit assignments will not occur.

## References

- [Java Language Specification — `8.10.4.2, Compact Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.2).
- [Java Language Specification — `8.10.4, Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
