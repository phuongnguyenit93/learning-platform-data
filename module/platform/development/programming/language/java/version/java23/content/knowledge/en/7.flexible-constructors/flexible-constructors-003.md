# Validating Parameters Before `super` or `this`

When writing constructors, we often need to validate input data before calling the superclass constructor with `super(...)` or delegating initialization to another constructor in the same class with `this(...)`. For example, an `Employee` needs to reject a negative salary before the `Person` constructor runs; a `RetryConfig` needs to normalize an operation code and compute the retry count before calling the constructor that accepts the full data.

Starting in **JDK 25**, Java allows placing statements in a constructor before the `super(...)` or `this(...)` invocation. This mechanism is called *Flexible Constructor Bodies* and became a stable feature via JEP 513. As a result, parameter validation and argument preparation can be written right inside the constructor, in the natural order of processing.

## 1. Java Versions and Feature Status

Flexible Constructor Bodies evolved through preview releases before becoming an official feature:

| JDK Version | JEP | Status |
| --- | --- | --- |
| JDK 22 | JEP 447 — Statements before `super(...)` | First preview |
| JDK 23 | JEP 482 — Flexible Constructor Bodies | Second preview |
| JDK 24 | JEP 492 — Flexible Constructor Bodies | Third preview |
| **JDK 25** | **JEP 513 — Flexible Constructor Bodies** | **Stable, no longer preview** |

The examples in this article use the stable syntax from JDK 25, which continues to work on JDK 26 and modern Java releases. When compiling with JDK 25 or later, there is no need to enable `--enable-preview` for this feature. If a project still sets a language level below 25, such as `--release 23` or `--release 24`, the compiler will not accept the syntax standardized in JDK 25.

Therefore, when reading Java 23 documentation, it is important to distinguish when the feature was introduced from its current status. Preview syntax in JDK 23 is not the configuration to use for a project already upgraded to JDK 25 or later.

## 2. Why Validate Before Calling Another Constructor?

Before Flexible Constructor Bodies, the `this(...)` or `super(...)` call had to be the first statement in a constructor. This made a seemingly simple requirement awkward to express: wanting to reject bad data before the superclass constructor performs its work.

Suppose the superclass logs, registers resources, or calls an external service in its constructor. If data is only checked after calling `super(...)`, those effects have already occurred before the invalid input is detected. Early validation helps the constructor fail immediately at the data boundary.

Another problem is needing to compute multiple arguments from a single input parameter. For instance, a constructor receives a time string `"09:45"`, while the superclass requires two integers for hours and minutes. With a prologue, we can parse the string, check bounds, and then pass the prepared variables into `super(hour, minute)`.

## 3. Flexible Constructor Structure

A constructor can now contain a group of statements before the constructor invocation and a group of statements after that invocation:

```java
class Child extends Parent {
    Child(Input input) {
        // Prologue: validate and prepare data
        var prepared = validate(input);

        super(prepared);

        // Epilogue: continue initializing Child's part
        finishInitialization();
    }
}
```

The group of statements preceding `super(...)` or `this(...)` is called the **prologue**. The group of statements following that call is called the **epilogue**. An explicit constructor invocation may appear at most once in the constructor body.

A constructor can choose one of two paths:

- `super(...)`: calls a constructor of the direct superclass.
- `this(...)`: calls another constructor in the same class to centralize initialization logic.

These two calls are mutually exclusive in a single constructor. A constructor cannot explicitly call both `this(...)` and `super(...)`; the constructor delegated to via `this(...)` will continue handling its initialization chain.

**Note on implicit invocation:** if a constructor body does not contain an explicit `super(...)` or `this(...)` call, Java inserts an implicit `super()` call before the statements in the constructor body. In that case, the written statements constitute the epilogue. To validate before the superclass's no-arg constructor, explicitly write `super()` after the validation section.

## 4. Validating Parameters Before `super(...)`

The following example models an employee inheriting from `Person`. The `Person` class is initialized only after the employee name and salary are valid.

```java
import java.util.Objects;

class Person {
    Person(String name) {
        System.out.println("Person initialized: " + name);
    }
}

final class Employee extends Person {
    private final String name;
    private final long salary;

    Employee(String name, long salary) {
        String checkedName = requireName(name);

        if (salary < 0) {
            throw new IllegalArgumentException("salary must be non-negative");
        }

        // Only call the superclass constructor after data is valid.
        super(checkedName);

        this.name = checkedName;
        this.salary = salary;
    }

    private static String requireName(String name) {
        Objects.requireNonNull(name, "name");
        String normalized = name.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return normalized;
    }
}
```

The processing sequence of `Employee` is:

1. Receives `name` and `salary` from the constructor parameters.
2. Calls the `static` method `requireName` to check for null, strip leading/trailing whitespace, and reject an empty string.
3. Checks that `salary` is non-negative.
4. Only when the checks succeed does it call `super(checkedName)`.
5. After the `Person` constructor finishes, assigns `Employee`'s own fields.

If `name` or `salary` is invalid, an exception is thrown in the prologue and the `Person` constructor has not been called. This is useful when the superclass constructor has side effects or requires normalized input data.

### Computing Multiple Arguments Before `super(...)`

The prologue can also perform multi-step processing, declare local variables, and use conditional statements or loops. For example, the superclass needs hours and minutes, while the subclass receives a string:

```java
class Time {
    Time(int hour, int minute) {
        System.out.printf("Time: %02d:%02d%n", hour, minute);
    }
}

final class Meeting extends Time {
    private final String title;

    Meeting(String title, String text) {
        String[] parts = text.split(":", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("time must use HH:mm format");
        }

        int hour = Integer.parseInt(parts[0]);
        int minute = Integer.parseInt(parts[1]);
        if (hour < 0 || hour > 23 || minute < 0 || minute > 59) {
            throw new IllegalArgumentException("time is out of range");
        }

        super(hour, minute);
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = title.strip();
    }
}
```

Parsing and validation happen before `Time` is initialized. If the string is malformed or out of bounds, `Time` is not called. Arguments to `super(...)` can come from local variables prepared in the prologue.

## 5. Validating and Normalizing Before `this(...)`

`this(...)` is often used to avoid duplicating logic across constructors in the same class. Flexible Constructor Bodies also allow validating parameters and computing default values before transferring initialization to another constructor.

For example, `RetryConfig` has a shorthand constructor receiving an operation code. The number of attempts is determined from the operation type, and then the constructor passes the normalized data to the full constructor:

```java
import java.util.Locale;
import java.util.Objects;

final class RetryConfig {
    private final String operation;
    private final int maxAttempts;

    RetryConfig(String rawOperation) {
        String normalized = normalizeOperation(rawOperation);
        int attempts = normalized.startsWith("critical-") ? 5 : 1;

        this(normalized, attempts);
    }

    private RetryConfig(String operation, int maxAttempts) {
        this.operation = operation;

        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        this.maxAttempts = maxAttempts;
    }

    private static String normalizeOperation(String operation) {
        Objects.requireNonNull(operation, "operation");
        String normalized = operation.strip().toLowerCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("operation must not be blank");
        }
        return normalized;
    }
}
```

The first constructor only processes input data and decides the number of attempts. The second constructor focuses on assigning fields and checking bounds for `maxAttempts`. If the operation code is invalid, the `this(...)` call does not take place.

When designing constructor chains, let one constructor be responsible for establishing the final invariants of the object. Convenience constructors can normalize or compute default values and then delegate via `this(...)`, avoiding scattered field assignments and validation logic.

### Case of Secondary `record` Constructors

A non-canonical `record` constructor must delegate to the canonical constructor via `this(...)`. The prologue can take data from parameters, parse, and validate before calling the canonical constructor:

```java
record Rectangle(float width, float height) {
    Rectangle(String dimensions) {
        if (dimensions == null) {
            throw new IllegalArgumentException("dimensions must not be null");
        }

        String[] parts = dimensions.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("expected width x height");
        }

        float width = Float.parseFloat(parts[0].strip());
        float height = Float.parseFloat(parts[1].strip());
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this(width, height);
    }
}
```

A `record` does not call `super(...)` in its constructors. Secondary constructors must pass valid values to the canonical constructor, where the components are initialized. The canonical constructor still has its own validation mechanism, such as a compact constructor, to protect record invariants.

## 6. Early Construction Context: What Is Allowed and Restricted

Statements in the prologue and argument expressions of `super(...)` or `this(...)` belong to the *early construction context*. The object being created has not completed its initialization, so Java restricts access to this object.

| Operation in prologue | Allowed? | Notes |
| --- | --- | --- |
| Reading constructor parameters | Yes | Parameters are already assigned when the constructor starts |
| Declaring and using local variables | Yes | `if`, loops, `try`, and `throw` can be used |
| Calling `static` methods | Yes | Suitable for calling validation and normalization helpers |
| Calling methods on parameters or independent objects | Yes | Those objects are not the instance being created |
| Reading instance fields of the object being created | No | Field initial values are not ready to be read |
| Calling instance methods of the object being created | No | Cannot use implicit or explicit `this` |
| Accessing members using `super` | No | The superclass part has not finished initializing |
| Passing `this` out or creating an inner class requiring current `this` | No | Risks exposing an incomplete object |
| Simple assignment to a field of the current class without an initializer | Yes, within JLS limits | This is a narrow exception to initialize a field before `super(...)`; the field cannot be read in the prologue |

The following example is invalid because the prologue reads an instance field and calls an instance method before `super()`:

```java
class Parent {
    Parent() { }
}

class InvalidChild extends Parent {
    private final int size;

    InvalidChild(int size) {
        if (this.size < size) {  // Error: reading field of the instance being created
            checkSize();         // Error: calling an instance method
        }
        super();
        this.size = size;
    }

    private void checkSize() { }
}
```

Replace that processing with parameters, local variables, or `static` methods:

```java
class Parent {
    Parent() { }
}

class ValidChild extends Parent {
    private final int size;

    ValidChild(int size) {
        validateSize(size);
        super();
        this.size = size;
    }

    private static void validateSize(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
    }
}
```

Note that the field assignment exception applies only to instance fields declared in the very class containing the constructor and having no initializer. It cannot be used to read a field's value, increment/decrement a field, call a setter, or modify a field declared in a superclass. When the task is simply parameter validation, the clearest approach remains operating on parameters and local variables.

## 7. Why Is Validation Before the Superclass Constructor Useful?

Besides avoiding side effects on bad input, early initialization also relates to a familiar design pitfall: a superclass constructor calling a method that can be overridden by a subclass.

```java
class Base {
    Base() {
        describe();
    }

    void describe() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final String label;

    Child(String label) {
        if (label == null) {
            throw new IllegalArgumentException("label must not be null");
        }
        this.label = label;
        super();
    }

    @Override
    void describe() {
        System.out.println(label);
    }
}
```

Here, the `label` field is assigned before the `Base` constructor runs. If `Base()` calls `describe()`, the overridden version in `Child` will read the assigned value instead of the default `null`. This is a special case where JDK 25 allows assigning a subclass field before `super()`.

However, if you have the ability to modify the superclass, a better design is usually not to call overridable methods from a constructor. You can move that call to an explicit initialization method after the object is constructed, or restrict overriding with `private`/`final` where appropriate. Assigning a field before `super()` should be treated as an intentional workaround for a situation that needs handling, not a reason for a superclass constructor to depend on subclass state.

## 8. When to Use a Prologue vs. a Factory Method

| Situation | Appropriate implementation approach |
| --- | --- |
| Validating a few parameters before calling `super(...)` | Put `if` and `throw` directly in the prologue |
| Normalizing data or computing multiple arguments for the superclass | Create local variables in the prologue and pass them to `super(...)` |
| Shorthand constructor needing to choose defaults before `this(...)` | Normalize and compute values in the prologue, then delegate with `this(...)` |
| Multiple constructors needing the same validation rule | Use a shared `static` method or delegate to a central constructor |
| Long validation workflow, many dependencies, or needing to return multiple result types | Use a static factory method to validate and create the object |

The prologue should be short and focused on parameter validation or argument preparation. If a constructor starts containing many business branches, performing I/O, querying databases, or coordinating multiple services, move that part to another layer or a static factory method. A constructor should keep the responsibility of establishing an object in a valid state.

## 9. Compilation Compatibility

With JDK 25 or later, code using Flexible Constructor Bodies can be compiled without enabling preview:

```bash
javac --release 25 -d out src/Employee.java
java -cp out Employee
```

If a project uses JDK 25 or JDK 26 as its default compiler, `--release` can be omitted when locking the target API/language level is unnecessary. When specifying `--release 23` or `--release 24`, the stable version of this syntax cannot be used because it is not yet part of the official language for those levels. Preview flags from JDK 22, 23, and 24 are only meaningful when actively maintaining source code for the corresponding preview release; they are unnecessary for modern projects already using JDK 25+.

## 10. Checklist for Writing Constructors with Early Validation

1. Decide whether the constructor will call `super(...)` or delegate with `this(...)`.
2. Put null checks, range checks, format checks, and simple business rules into the prologue.
3. Use parameters and local variables to compute arguments; do not read fields or call instance methods of the object being created.
4. Only call `super(...)` or `this(...)` after the required data is valid.
5. Keep a single place responsible for establishing invariants and assigning the final fields.
6. If there is no explicit constructor invocation, remember that an implicit `super()` runs before the written body.
7. Check the project language level: the stable syntax requires JDK 25 or later.

Flexible Constructor Bodies allow validation and data preparation to happen right before another constructor begins running. By using only parameters, local variables, and `static` methods in the prologue, we can validate inputs clearly, fail early on invalid data, and keep the object initialization chain easy to understand.

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — feature standardized in JDK 25.
- [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — preview history in JDK 24.
- [Flexible Constructor Bodies — Java SE 26 Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context, field initialization, and records.
- [Java Language Specification, §8.8.7 Constructor Body — Java SE 26](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.8.7) — constructor body structure and prologue/epilogue rules.
- [Java Language Specification, §8.8.7.1 Constructor Invocations — Java SE 26](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.8.7.1) — `this(...)` and `super(...)` invocations.
- [Java Language Changes for Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms JEP 513 belongs to Java SE 25.
