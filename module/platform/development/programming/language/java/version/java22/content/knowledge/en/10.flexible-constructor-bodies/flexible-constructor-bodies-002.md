# Organizing Processing Before and After super or this Constructor Invocations

## Flexible Constructor Bodies in Modern Java

In module `JAVA_VERSION_JAVA22`, it is important to distinguish the version that introduced a feature from its status on current JDKs. Flexible Constructor Bodies first appeared as a preview in JDK 22 with JEP 447, continued in preview in JDK 23 and JDK 24, and then became an official language feature in JDK 25 via JEP 513. On JDK 25, 26, and 27, this feature can be used without enabling `--enable-preview`.

**Current status:** JEP 513 has been stable since JDK 25. The examples in this article use the official syntax from JDK 25 onward. Preview releases JDK 22–24 are mentioned only to explain the history and upgrade considerations.

Previously, an explicit `super(...)` or `this(...)` invocation had to appear at the beginning of a constructor body. That rule made it awkward for developers to validate data or compute arguments before the superclass constructor ran. Flexible Constructor Bodies allow valid statements to be placed before a constructor invocation, provided that processing does not access the object being initialized in a prohibited way.

A constructor body can therefore consist of two parts:

- **Prologue:** statements appearing before an explicit `super(...)` or `this(...)` constructor invocation.
- **Epilogue:** statements appearing after that constructor invocation.

```java
class Child extends Parent {
    Child(String input) {
        // Prologue: validate and prepare data
        String normalized = input.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("input must not be blank");
        }

        super(normalized);

        // Epilogue: can use this and instance members
        System.out.println(this.getClass().getSimpleName());
    }
}
```

## 1. Why Are Prologue and Epilogue Needed?

Constructors often need to prepare arguments for the superclass, check validity conditions, or set certain subclass fields before the superclass constructor runs. Prior to JDK 25, some of that work had to be pushed into `static` methods, nested directly inside the arguments of `super(...)`, or performed after the superclass constructor had already executed.

For example, if a superclass validates data in its constructor, the subclass can validate input before calling the superclass:

```java
class Message {
    private final String text;

    Message(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }
}

class NonEmptyMessage extends Message {
    NonEmptyMessage(String raw) {
        String normalized = java.util.Objects.requireNonNull(raw).strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("message must not be blank");
        }

        super(normalized);
    }
}
```

If the data is invalid, the constructor throws an exception right in the prologue. The `Message` constructor has not yet been called, so no superclass side effects occur for an invalid object.

The prologue can also compute multiple values using local variables and pass the results to `super(...)` or `this(...)`. This approach gives validation and data preparation a clear structure instead of cramming all expressions into the constructor argument list.

## 2. Early Construction Context and Object Access Restrictions

Statements in the prologue and argument expressions of `super(...)` or `this(...)` belong to an *early construction context*. The current object has not yet completed its superclass constructor invocation, so code in this context cannot use it as an already initialized object.

In an early construction context, you generally cannot:

- Use the `this` expression to read or pass the object being initialized.
- Read instance fields of the class being initialized or instance fields inherited from a superclass.
- Call instance methods or create method references bound to the object being initialized.
- Access superclass members or invoke superclass methods via `super`.
- Instantiate an inner class that requires the object being initialized as its enclosing instance.

You can use constructor parameters, local variables, constants and `static` methods, or other independent objects. Those operations do not require accessing the incomplete instance.

Invalid example:

```java
class InvalidChild extends Parent {
    private int value;

    InvalidChild(int value) {
        System.out.println(this.value); // Cannot read an instance field in the prologue.
        printValue();                    // Cannot call an instance method in the prologue.
        super();
    }

    void printValue() { }
}
```

Field assignment is governed by the narrow exception described in the next section: only a simple assignment to an instance field declared in the same class without an initializer is allowed in the prologue.

## 3. Assigning Instance Fields Before Calling super

A key aspect of JEP 513 is allowing assignment to an instance field of the class being initialized before `super(...)`, provided that field is declared without an initializer. This is useful when the superclass constructor calls a method that may be overridden in a subclass.

Consider a superclass that calls a hook in its constructor:

```java
class Base {
    Base() {
        showState();
    }

    void showState() {
        System.out.println("Base");
    }
}
```

If the subclass only assigns `id` after the superclass constructor completes, the overridden hook can observe the default value `0`:

```java
class Child extends Base {
    private final int id;

    Child(int id) {
        super();
        this.id = id;
    }

    @Override
    void showState() {
        System.out.println("id = " + id);
    }
}
```

When `Base()` calls `showState()`, the method dispatches to `Child.showState()` before the assignment to `id` runs. The printed output is `id = 0`.

With Flexible Constructor Bodies, you can assign the blank field before `super()`:

```java
class SafeChild extends Base {
    private final int id;

    SafeChild(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        this.id = id;
        super();
    }

    @Override
    void showState() {
        System.out.println("id = " + id);
    }
}
```

When `Base()` invokes the hook, `id` has already been assigned, and the output is `id =` followed by the passed value. This assignment statement is an exception permitted by the language in an early construction context.

### Rules for Early Assignment

| Operation Before `super(...)` | Valid? | Explanation |
| --- | --- | --- |
| `this.id = id;` | Yes, if `id` is a field declared in the current class with no initializer | This is an allowed simple assignment to a blank instance field. |
| `id = id + 1;` where `id` is an instance field | No | Requires reading the current value of the field. |
| `this.id++;` | No | Incrementing requires reading the field and is not an allowed simple assignment. |
| `System.out.println(this.id);` | No | Reads the state of the object being initialized. |
| `this.print();` or `print();` | No | Calls an instance method before the superclass constructor completes. |
| `this.name = name;` if `name` already has an initializer | No | The exception applies only to fields declared without an initializer. |
| `staticValidate(value);` | Yes | Calls a static method without needing the instance being initialized. |

Early assignments must still obey Java's definite assignment rules. A blank `final` field must be assigned exactly once along every valid execution path. This exception cannot be used to read an uninitialized field or to modify a field that already has an initializer.

**Design safety note:** the example above addresses the case where a superclass constructor calls an overridden method. However, calling overridable methods from a constructor remains a design to handle with caution because other subclass fields and instance initializers have not yet run. Prefer avoiding calls to overridable methods in superclass constructors; use early assignment only when compatibility with an existing API requires it or there is a clear reason.

## 4. Preparing Data Before a this(...) Invocation

`this(...)` invokes another constructor in the same class. The prologue allows validating or normalizing data before delegating initialization to the target constructor.

For example, the `Port` class accepts a string input and delegates to a constructor taking an integer:

```java
import java.util.Objects;

class Port {
    private final int number;

    Port(String raw) {
        String normalized = Objects.requireNonNull(raw).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("port is required");
        }

        int parsed = Integer.parseInt(normalized);
        this(parsed);
    }

    Port(int number) {
        if (number < 1 || number > 65_535) {
            throw new IllegalArgumentException("port out of range");
        }

        this.number = number;
    }

    int number() {
        return number;
    }
}
```

The `Port(String)` constructor normalizes and parses the string before calling `this(parsed)`. The `Port(int)` constructor is responsible for range validation and field assignment. As a result, every object creation path shares the same port initialization logic.

When a constructor uses `this(...)`, the invoked constructor is responsible for completing the initialization chain. Do not assign the same blank final field in the calling constructor and then assign it again in the target constructor; definite assignment rules require blank final fields to remain unassigned after the argument list of an alternate constructor invocation.

## 5. When super() or this() Is Not Explicitly Written

If a constructor body has no explicit constructor invocation, Java automatically inserts a no-argument `super()` call. The statements in the constructor body then belong to the epilogue and run after the superclass constructor.

Example:

```java
class Child extends Parent {
    Child(int value) {
        validate(value);
        // Implicit super() was already called before this statement.
    }

    private static void validate(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("negative value");
        }
    }
}
```

The snippet above still calls the `Parent()` constructor before running `validate(value)`. If you want validation to run before the superclass constructor, write an explicit invocation after the prologue:

```java
class Child extends Parent {
    Child(int value) {
        validate(value);
        super();
    }

    private static void validate(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("negative value");
        }
    }
}
```

A constructor may contain at most one explicit constructor invocation: either `this(...)` or `super(...)`. You cannot place two such calls in different `if` branches. If you need to choose among multiple initialization paths, compute the arguments in the prologue and call one appropriate constructor, or use a static factory method to select the constructor.

## 6. Record Constructors

Records have their own initialization rules:

- A record cannot explicitly call `super(...)`.
- A non-canonical constructor must call another constructor of the same record using `this(...)`.
- Statements may precede `this(...)` in a non-canonical constructor to parse or validate data.
- The canonical constructor is responsible for initializing the components; a compact canonical constructor uses automatic component assignment after the compact constructor body.

Example of a record accepting a coordinate string:

```java
record Point(int x, int y) {
    Point(String text) {
        String[] parts = java.util.Objects.requireNonNull(text)
            .split(",", -1);

        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected x,y");
        }

        int parsedX = Integer.parseInt(parts[0].strip());
        int parsedY = Integer.parseInt(parts[1].strip());
        this(parsedX, parsedY);
    }
}
```

The `Point(String)` constructor is noncanonical. It parses data in the prologue and then invokes the canonical constructor `Point(int, int)` via `this(...)`.

### Preview Caveat Specific to JDK 27

Flexible Constructor Bodies have been stable since JDK 25. However, the Java SE 27 documentation notes a change tied to preview features: if preview features are enabled on JDK 27, record constructor code is treated as being in an early construction context, similar to value classes currently in preview. Therefore, calling instance methods or using `this` inside a record constructor body may be rejected by the compiler when preview is enabled.

This behavior is tied to JDK 27 preview features, not a requirement for using stable JEP 513. For applications not using preview, apply the Java SE 25+ record constructor rules as normal. Do not enable `--enable-preview` just to use Flexible Constructor Bodies.

## 7. Initialization Order and Impact on Field Initializers

During regular class object creation, the key steps can be pictured as follows:

1. Memory for the object is allocated and fields receive their default values (`0`, `false`, `null`).
2. The constructor prologue executes if there is an explicit constructor invocation; only operations valid in an early construction context may run here.
3. The `super(...)` invocation executes. After the superclass constructor finishes, instance field initializers and instance initializers of the current class execute in textual order.
4. The epilogue of the current constructor executes.

When a constructor calls `this(...)`, the invoked constructor continues the initialization chain and eventually calls the superclass constructor. Constructors in the chain do not re-run all field initializers of the same class multiple times.

The key takeaway is that assigning a blank field in the prologue happens before instance initializers run. Java only allows early assignment to fields without initializers to prevent an assigned value from being overwritten by a field initializer after the `super(...)` call.

## 8. When Should You Use Flexible Constructor Bodies?

| Scenario | How to Use It |
| --- | --- |
| Validate parameters before the superclass constructor performs side effects | Put validation in the prologue, then call `super(...)`. |
| Normalize or convert parameters before passing them to the superclass | Create local variables in the prologue and pass them to `super(...)`. |
| Pass data from an overloaded constructor to the primary constructor | Parse the data, then call `this(...)`. |
| Superclass constructor calls an overridden hook that needs to read a subclass blank field | Consider assigning the blank field before `super(...)`, while also reviewing the design of calling overridden methods in constructors. |
| Need to use `this`, read fields, or call instance methods | Place the processing after `super(...)`/`this(...)` in the epilogue. |
| Need multiple constructor selection branches or complex object creation logic | Use a static factory method or builder to select how to initialize. |

## 9. Preview History and Compilation

| JDK | Status | JEP |
| --- | --- | --- |
| 22 | First preview, originally named *Statements before super(...)* | JEP 447 |
| 23 | Second preview, renamed to *Flexible Constructor Bodies* | JEP 482 |
| 24 | Third preview | JEP 492 |
| 25 | Stable, no longer requires enabling preview | JEP 513 |
| 26 and 27 | Stable | JEP 513 |

When compiling with JDK 25 or later, you can use the standard syntax:

```bash
javac --release 25 -d out src/example/NonEmptyMessage.java
```

Or if the project targets JDK 27:

```bash
javac --release 27 -d out src/example/NonEmptyMessage.java
```

Do not add `--enable-preview` for Flexible Constructor Bodies on these JDKs. If maintaining old preview source code from JDK 22–24, review and migrate it to the stable JEP 513 specification; do not assume preview flags from older releases can be used verbatim on newer JDKs.

## Conclusion

Flexible Constructor Bodies divide a constructor into a prologue and an epilogue, enabling validation, normalization, and data preparation before `super(...)` or `this(...)`. The prologue remains subject to early construction context restrictions: no reading or invoking the instance being initialized, except for simple assignments to blank fields of the current class according to Java's rules. JEP 513 has been stable since JDK 25, so this feature can be used on modern JDKs without enabling preview. When working with records on JDK 27 with preview features enabled, be mindful of the extended early construction context rules described in the JDK 27 documentation.

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 447: Statements before super(...)](https://openjdk.org/jeps/447)
- [Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java SE 27 — The Java Language Specification, Chapter 8: Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html)
- [Java SE 25 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html)
- [JDK 25 Release Notes: Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
