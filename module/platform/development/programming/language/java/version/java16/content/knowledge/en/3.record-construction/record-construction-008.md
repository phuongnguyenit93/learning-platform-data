# Avoid Calling Accessors Before the Compact Constructor Finishes

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements still useful in modern Java, especially `record`. This lesson explains the mistake of calling an accessor while a compact constructor is still running and component fields have not been assigned yet.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish implicit parameters from component fields inside a compact constructor.
- Explain why an accessor called too early can return `null`, `0`, or `false`.
- Recognize errors when calling accessors or instance methods that depend on components before the constructor completes.
- Use implicit parameters to validate, normalize, and compare data.
- Avoid calling `toString()`, `hashCode()`, or publishing `this` before record initialization finishes.
- Organize complex logic using `static` helpers or a full canonical constructor.

## 1. The Problem: Accessors Do Not Reflect Input Values Yet

Consider the record:

```java
public record Customer(String name, int age) {
    public Customer {
        name = name.strip();

        System.out.println(name);   // An
        System.out.println(name()); // null
        System.out.println(age());  // 0
    }
}
```

When calling:

```java
new Customer("  An  ", 28);
```

You might expect `name()` to return `"An"` and `age()` to return `28`. Yet inside the compact constructor body, the compiler-generated accessors can still return `null` and `0`.

The reason: `name` and `age` are **implicit parameters** of the compact constructor. The accessors `name()` and `age()` read the object's **component fields**. The compiler assigns those fields only after the entire compact constructor body completes normally.

Therefore, parameter values and field values are not yet the same while the constructor body is running.

Java does not rewrite accessor calls into reads of implicit parameters. Calling `name()` is a normal method invocation and compiles cleanly; the generated accessor still reads the field. As a result, the bug typically surfaces only at runtime.

## 2. Initialization Sequence

Given the declaration:

```java
public record Customer(String name, int age) {
    public Customer {
        name = name.strip();
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

Initialization proceeds in this sequence:

1. Java receives the arguments and initializes the implicit parameters `name` and `age`.
2. The compact constructor body begins executing.
3. Statements in the body validate or reassign parameters.
4. If the body completes normally, the compiler assigns the final value of each parameter to its corresponding component field, in the order declared in the record header.
5. After the constructor completes, accessors read the assigned fields.

For example, after step 3, parameter `name` may be `"An"` while field `this.name` has not yet received that value. Only when step 4 occurs does the field receive `"An"`.

This behavior is specified in the Java Language Specification, Section `8.10.4.2`. A compact constructor is designed so its body focuses on validating or normalizing parameters; the compiler takes care of assigning component fields afterward.

## 3. Why Do Accessors Return Default Values?

Each record component corresponds to a field. Before assignment, a field holds its Java default value:

| Component type | Default value before assignment |
| --- | --- |
| Reference types, e.g. `String`, `List` | `null` |
| `byte`, `short`, `int` | `0` |
| `long` | `0L` |
| `float` | `0.0f` |
| `double` | `0.0d` |
| `char` | `'\u0000'` |
| `boolean` | `false` |

The compiler-generated accessor returns the corresponding component field. Because the field has not yet received the value from the implicit parameter, the accessor observes the field's default value.

Example:

```java
public record Defaults(String text, int count, boolean enabled) {
    public Defaults {
        System.out.println(text());    // null
        System.out.println(count());   // 0
        System.out.println(enabled()); // false
    }
}
```

Calling `new Defaults("ready", 5, true)` does not make the accessors return the input data inside the compact constructor body. They only read the fields after the compiler assigns them at the end of the body.

## 4. Common Bug: Using an Accessor for Validation

The following example has a bug:

```java
import java.util.Objects;

public record UserName(String value) {
    public UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value().isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

`value().isEmpty()` calls the `value()` accessor. The generated accessor reads `this.value`, which has not been assigned by the compiler yet. `value()` returns `null`, so calling `isEmpty()` throws `NullPointerException`.

The fix is to use the implicit parameter `value`:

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

Here, `value` is the parameter that has been null-checked and normalized. `value.isEmpty()` checks the exact value that the compiler will assign to the field when the constructor body completes normally.

**Practical rule:** inside a compact constructor, use component names directly to read and process values. Do not call the record's own accessors to obtain input data.

## 5. Instance Methods Can Also Read Unfinished State

The issue is not limited to accessors. Any instance method that reads component fields can observe default values if called inside a compact constructor body.

Example:

```java
public record Account(String owner, int balance) {
    public Account {
        if (isOverdrawn()) {
            throw new IllegalArgumentException("balance must not be negative");
        }
    }

    public boolean isOverdrawn() {
        return balance() < 0;
    }
}
```

`isOverdrawn()` calls `balance()`. Inside the compact constructor body, the accessor can return `0` even if the `balance` parameter is negative. Thus, the check may fail to catch invalid data.

Fix by checking the parameter directly:

```java
public record Account(String owner, int balance) {
    public Account {
        if (balance < 0) {
            throw new IllegalArgumentException("balance must not be negative");
        }
    }

    public boolean isOverdrawn() {
        return balance() < 0;
    }
}
```

Once the object is constructed, `isOverdrawn()` works normally because the field has been assigned. Simply avoid calling it while the compact constructor is still executing.

## 6. Extract Logic to a Static Helper

When validation rules are complex, you can extract them into a `static` helper and pass the needed parameters:

```java
public record DateRange(
        java.time.LocalDate start,
        java.time.LocalDate end
) {
    public DateRange {
        validate(start, end);
    }

    private static void validate(
            java.time.LocalDate start,
            java.time.LocalDate end
    ) {
        java.util.Objects.requireNonNull(start, "start");
        java.util.Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                    "start must not be after end"
            );
        }
    }
}
```

`validate(start, end)` is a static method. It receives data from the implicit parameters and does not need to read component fields through `this` or accessors.

This structure helps:

- Avoid depending on uninitialized instance state.
- Test validation logic independently.
- Reuse rules elsewhere.
- Keep the compact constructor body short and clear.

If a helper needs to normalize data and return the result, assign the result back to the implicit parameter:

```java
public record ProductCode(String value) {
    public ProductCode {
        value = normalize(value);
    }

    private static String normalize(String value) {
        if (value == null) {
            throw new IllegalArgumentException("value is required");
        }

        String normalized = value.strip().toUpperCase(java.util.Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }

        return normalized;
    }
}
```

After `normalize(value)` returns, the parameter `value` holds the normalized value. The compiler uses that final value to assign the field at the end of the constructor.

## 7. Do Not Call Object Representation Methods Too Early

Records provide `toString()`, `equals()`, and `hashCode()` based on component fields. The automatically generated implementations use field values directly; they do not substitute implicit parameters inside a compact constructor.

Example:

```java
public record Message(String text, int priority) {
    public Message {
        text = text.strip();

        System.out.println(this);
        System.out.println(hashCode());
    }
}
```

Inside the constructor body, `toString()` may display `text=null` and `priority=0`. `hashCode()` is also computed from fields that have not yet received the input values.

Therefore, do not use these methods to log or inspect record state inside a compact constructor. If you need to log input data, log the parameters:

```java
public record Message(String text, int priority) {
    public Message {
        text = text.strip();

        System.out.println(
                "text=" + text + ", priority=" + priority
        );
    }
}
```

This displays the available data accurately without reading component fields before initialization completes.

## 8. Avoid Publishing `this` Before the Constructor Completes

Another risky case is publishing the `this` reference before the constructor completes:

```java
// Avoid: the registry may retain an incompletely initialized object.
public record EventConfig(String topic) {
    public EventConfig {
        EventRegistry.register(this);
        topic = topic.strip();
    }
}
```

If `register` stores the object or passes it to a callback that runs immediately, external code can call accessors while fields still hold default values.

Finish creating the record first, then register it:

```java
public record EventConfig(String topic) {
    public EventConfig {
        topic = java.util.Objects.requireNonNull(topic, "topic").strip();

        if (topic.isEmpty()) {
            throw new IllegalArgumentException("topic is required");
        }
    }
}

// Publish only after construction finishes.
EventConfig config = new EventConfig("orders");
EventRegistry.register(config);
```

This is a general rule of safe initialization: do not let an object be observed from outside before its state is complete.

## 9. When Is a Full Canonical Constructor Useful?

A compact constructor defers field assignment until the end of the body. A full canonical constructor lets you control assignment order:

```java
public record Rectangle(int width, int height) {
    public Rectangle(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this.width = width;
        this.height = height;

        // Fields are now assigned; accessors read component values.
        validateArea();
    }

    private void validateArea() {
        if ((long) width() * height() > 1_000_000L) {
            throw new IllegalArgumentException("area is too large");
        }
    }
}
```

In this example, both fields are assigned before `validateArea()` calls the accessors. If the check fails, the constructor still throws an exception and no object is returned to the caller.

However, if you only need to check inputs, the simpler approach is still to use constructor parameters or a static helper directly. Do not switch to the full form merely to call accessors when an expression on the parameters is already clear enough.

## 10. Comparing When Parameters vs. Accessors Are Read

| Point in compact constructor | `name` | `name()` |
| --- | --- | --- |
| As soon as the body begins | Input argument value passed in | Reads unassigned field |
| After `name = name.strip()` | Normalized value | Still reads unassigned field |
| After body completes normally and compiler assigns fields | Constructor body has finished | Accessor in external code reads stored value |
| If body throws an exception | May have been checked/transformed before failure | No object is successfully constructed for callers to access |

This table applies to compiler-generated accessors. If you declare an explicit accessor with custom logic, the method's result depends on that implementation; even then, you should not call it in place of implicit parameters inside a compact constructor.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `name()` in a compact constructor | May receive `null` instead of the input parameter. | Use `name`. |
| Calling `age()` to check bounds | May receive `0` instead of the passed-in age. | Use `age`. |
| Calling an instance method that reads accessors | The method may operate on default field values. | Use a static helper taking parameters. |
| Logging `this` or calling `toString()` | Logs may contain default component values. | Log parameters directly. |
| Calling `hashCode()` before fields are assigned | Hash code is computed from incomplete state. | Only use after the constructor completes. |
| Passing `this` into a registry or callback | Other code may observe an incomplete object. | Publish the object after construction finishes. |
| Assuming parameter and accessor are the same variable | Confuses parameter value with field value. | Distinguish component names from accessor methods. |
| Using a compact constructor while needing control over field assignment order | Compact constructors forbid manual field assignment. | Consider a full canonical constructor. |

## 12. Practice Exercises

### Exercise 1: Predict the output

Given the record:

```java
public record User(String name, int age) {
    public User {
        name = name.strip();

        System.out.println(name);
        System.out.println(name());
        System.out.println(age());
    }
}
```

When calling `new User("  Mai  ", 21)`, what are the three lines printed?

**Answer:** `Mai`, `null`, `0`. The first line reads the normalized parameter; the next two lines call accessors that read component fields before the compiler assigns them.

### Exercise 2: Fix the validation bug

```java
public record Email(String value) {
    public Email {
        value = value.strip();

        if (value().isEmpty()) {
            throw new IllegalArgumentException("email is required");
        }
    }
}
```

**Answer:** Replace `value().isEmpty()` with `value.isEmpty()`. Parameter `value` is the value to validate inside the compact constructor body.

### Exercise 3: Extract a helper

Write a compact constructor for `record Range(int min, int max)` and use a static helper to reject `min > max`.

**Reference answer:**

```java
public record Range(int min, int max) {
    public Range {
        validate(min, max);
    }

    private static void validate(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min must not exceed max");
        }
    }
}
```

The helper receives the implicit parameters directly and does not read accessors.

### Exercise 4: When can accessors be called?

In a full canonical constructor, after all component fields have been assigned, can you call an accessor to perform an additional check?

**Answer:** Yes, because the fields have already been assigned before the call. Still, prefer using parameters or an appropriate helper if that is simpler and does not need to depend on instance state.

## Key Takeaways

In a compact constructor, component names are implicit parameters while accessors are methods reading component fields. The compiler assigns fields only after the constructor body completes normally. Therefore, calling accessors or field-dependent instance methods too early can return `null`, `0`, or `false` instead of input data. Use implicit parameters for validation and normalization, extract complex logic to static helpers, avoid logging or publishing `this` before initialization completes, and only use accessors after fields have been assigned.

## References

- [Java Language Specification — Java SE 16, `8.10.4.2 Compact Canonical Constructors](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html#jls-8.10.4.2).
- [Java Language Specification — Java SE 16, `4.12.5 Initial Values of Variables](https://docs.oracle.com/javase/specs/jls/se16/html/jls-4.html#jls-4.12.5).
- [Java Language Specification — Java SE 26, `8.10.4.2 Compact Canonical Constructors](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10.4.2).
- [Error Prone — RecordAccessorInCompactConstructor](https://errorprone.info/bugpattern/RecordAccessorInCompactConstructor).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
