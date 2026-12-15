# Converting Input Validation Code to Official Syntax and Checking Compiler Errors

## Objectives

After this lesson, you will be able to:

- Move constructor validation into the prologue before `super(...)` or `this(...)`.
- Distinguish permitted from prohibited operations in an *early construction context*.
- Proactively initialize subclass fields before the superclass constructor runs when necessary.
- Use `javac` on JDK 25 or JDK 27 to verify the official syntax and read compiler errors.

## Feature Status on Modern JDKs

Flexible Constructor Bodies were standardized by JEP 513 in JDK 25. This is an official language feature and continues to be supported on JDK 27. No preview flag or separate JVM flag is needed.

Preview history is only for recognizing older code: the feature was first previewed in JDK 22 with JEP 447 (*Statements before super(...)*), continued in JDK 23 with JEP 482 and JDK 24 with JEP 492. Starting with JDK 25, write using the final syntax of JEP 513.

JEP 512 (*Compact Source Files and Instance Main Methods*) also became official in JDK 25. This is an independent feature for writing short test programs using compact source files and an instance `main`; it does not change constructor rules. The inheritance examples below still use explicitly named classes to focus on constructors.

## Problem with the Previous Way of Writing Constructors

In stable language mode prior to JDK 25 (or with preview disabled on JDK 22–24), the superclass constructor call `super(...)` or same-class constructor call `this(...)` had to appear at the start of the constructor. Therefore, if you wanted to validate parameters before creating the superclass part, you often had to move validation into a static helper and call the helper inside an argument to `super(...)`.

For example, the `PositiveBigInteger` class only accepts positive integers:

```java
import java.math.BigInteger;

public final class PositiveBigInteger extends BigInteger {

    public PositiveBigInteger(long value) {
        super(toPositiveDecimal(value));
    }

    private static String toPositiveDecimal(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        return Long.toString(value);
    }
}
```

This approach remains valid and is not a deprecated API. However, if validation involves multiple steps, pushing all the logic into a helper solely to satisfy `super(...)` placement can make the initialization flow harder to read.

## Switching to Flexible Constructor Bodies

JEP 513 allows placing statements that do not access the instance being created before an explicit constructor invocation. The part preceding `super(...)` or `this(...)` is called the *prologue*; the part following it is the *epilogue*.

We can move validation directly into the constructor:

```java
import java.math.BigInteger;

public final class PositiveBigInteger extends BigInteger {

    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }

        super(Long.toString(value));
    }
}
```

The execution order is:

1. Validate `value` in the prologue.
2. If invalid, throw an exception and the constructor terminates; the superclass constructor does not run.
3. If valid, compute arguments and call `super(...)`.
4. Continue with the constructor's epilogue after the superclass constructor finishes.

The benefit is that validation and preparing superclass arguments live in the same place, clearly expressing preconditions before the superclass object is initialized.

## Early Construction Context: What Can Be Done Before super?

Statements in the prologue and arguments to an explicit constructor invocation are in an *early construction context*. At this stage, the current instance has not completed initialization. The core rule is that the instance cannot be read or used as an already existing object.

| Operation in Prologue | Valid? | Explanation |
|---|---|---|
| Reading constructor parameters and local variables | Yes | These are input data and do not require accessing the instance. |
| Using `if`, `switch`, loops, or throwing exceptions | Yes | Can validate and prepare data before calling another constructor. |
| Calling static methods or reading static fields | Yes | Static members do not require the instance being created. |
| Creating and using local variables | Yes | As long as they do not access the instance being created. |
| Assigning a value to a field of the class being initialized, e.g. `this.id = id` | Yes | Java permits initializing fields before `super(...)`; that field cannot be read in the prologue. |
| Reading an instance field, e.g. `this.id` or `id` when it is a field | No | Instance values are not yet ready to be read. |
| Calling an instance method, e.g. `validate()` or `this.validate()` | No | The call could observe uninitialized state of the instance. |
| Using `this` as a value or using `super` to access members | No | Cannot use the current instance before the superclass constructor runs. |

One intentional exception is field assignment. For example, `this.id = id;` is permitted, whereas an expression reading `this.id` remains invalid. Do not generalize this exception into permission to call methods or pass `this` to another function.

## Example: Initializing a Subclass Field Before the Superclass Constructor

A superclass constructor may call a method that can be overridden. If the overridden method in the subclass reads a subclass field, that field could still hold its default value when the superclass constructor calls the method.

```java
class Base {
    Base() {
        printId();
    }

    void printId() {
        System.out.println("Base");
    }
}

class SafeChild extends Base {
    private final int id;

    SafeChild(int id) {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }

        // Assign the field before Base constructor calls printId().
        this.id = id;
        super();
    }

    @Override
    void printId() {
        System.out.println(id);
    }
}
```

When running `new SafeChild(42)`, `id` is assigned the value `42` before `Base()` executes. Thus, the `printId()` call from the superclass constructor sees the value `42` instead of the default value `0`.

This is a particularly useful case of JEP 513: beyond parameter validation, the prologue can also assign fields to ensure subclass invariants before the superclass constructor calls an overridden method. Only use this technique when genuinely necessary; in general, superclass constructors should avoid calling overridable methods because the object is still under construction.

## Using this(...) to Delegate Constructors

Flexible Constructor Bodies also allow performing validation or preparing parameters before calling another constructor in the same class using `this(...)`.

```java
public final class UserName {
    private final String value;

    public UserName(String value) {
        this.value = value;
    }

    public UserName(String rawValue, boolean trim) {
        if (rawValue == null) {
            throw new IllegalArgumentException("rawValue must not be null");
        }

        String normalized = trim ? rawValue.trim() : rawValue;
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        this(normalized);
    }
}
```

The second constructor validates and normalizes parameters first, then delegates field assignment to the first constructor. A constructor may have only one explicit call: either `this(...)` or `super(...)`, never both.

## Rules When super(...) Is Not Written

For an ordinary class constructor, if the constructor contains no explicit constructor invocation, Java automatically inserts an implicit `super()` call. The constructor body then executes after this implicit call. Records have separate constructor rules covered in the next section.

This means the following code does **not** validate before the superclass constructor:

```java
class Child extends Base {
    Child(int value) {
        validate(value); // Runs after implicit super().
    }

    private static void validate(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
```

If validation is needed before the superclass constructor, place an explicit `super(...)` after the prologue:

```java
class Child extends Base {
    Child(int value) {
        validate(value);
        super();
    }

    private static void validate(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
```

Here `validate` must be a static method. If it were an instance method, the compiler would reject the call because the instance is not ready yet.

## Record Constructors

Records can also use statements before a `this(...)` call in a non-canonical constructor. Example:

```java
record Pair<T extends Number>(T x, T y) { }

record RectanglePair(float length, float width) {
    public RectanglePair(Pair<Float> corner) {
        if (corner == null) {
            throw new IllegalArgumentException("corner must not be null");
        }

        float x = corner.x().floatValue();
        float y = corner.y().floatValue();
        if (x < 0 || y < 0) {
            throw new IllegalArgumentException("coordinates must not be negative");
        }

        this(x, y);
    }
}
```

The `RectanglePair(Pair<Float>)` constructor is not the canonical constructor, so it must delegate to the canonical constructor via `this(x, y)`. Checks and computations in the prologue help guarantee valid data before delegation.

A record's compact canonical constructor is a different case: it is used to validate or normalize component parameters, while the compiler automatically generates the component field assignments. Do not place `super(...)` or `this(...)` calls inside a compact canonical constructor.

## Checking Compiler Errors

When learning a syntax change, test both valid examples and intentionally invalid examples. This helps distinguish old syntax errors from the actual restrictions of an early construction context.

### Valid Case

File `PositiveBigInteger.java` using validation before `super(...)`:

```java
import java.math.BigInteger;

public final class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        super(Long.toString(value));
    }
}
```

On JDK 25 or JDK 27, compile without enabling preview:

```bash
javac --release 25 PositiveBigInteger.java
```

Or check against the JDK 27 language level:

```bash
javac --release 27 PositiveBigInteger.java
```

Both commands use the final syntax. Do not add `--enable-preview`.

### Invalid Case: Reading a Field Before super(...)

```java
class InvalidChild extends Base {
    private int id;

    InvalidChild(int value) {
        if (this.id != value) { // Error: reading instance field in prologue.
            throw new IllegalArgumentException();
        }
        super();
    }
}
```

The compiler reports an error because the prologue cannot read fields of the instance being initialized. To store the parameter, assign the field via `this.id = value;` before `super()`; do not read the field back in the prologue.

### Invalid Case: Calling an Instance Method

```java
class InvalidChild extends Base {
    InvalidChild(int value) {
        if (!isValid(value)) { // Error: isValid is an instance method.
            throw new IllegalArgumentException();
        }
        super();
    }

    private boolean isValid(int value) {
        return value > 0;
    }
}
```

Changing `isValid` to `private static boolean isValid(int value)` makes the call in the prologue valid. Exact error messages may vary across compiler versions, but the underlying cause remains accessing the instance before the superclass constructor runs.

### How to Test with the Compiler

Save valid and invalid examples in separate files, then run `javac --release 27`. Valid examples must compile; invalid examples must fail. Do not combine two classes with the same name in a single compilation run.

For historical reference, JDK 24 previously required `--enable-preview --release 24` when compiling Flexible Constructor Bodies and `java --enable-preview` when running the corresponding class. That is historical information only; current lessons and application code should use JDK 25+ in non-preview mode.

## Notes on Preview in JDK 27

JEP 513 and JEP 512 are both final features requiring no preview. Java SE 27 has JEP 532 (*Primitive Types in Patterns, instanceof, and switch*) in its fifth preview; this lesson does not use that feature. If experimenting with JEP 532 separately, use `javac --enable-preview --release 27` and run with `java --enable-preview`.

Oracle Java SE 27 also notes a separate interaction in the Flexible Constructor Bodies section: when preview features are enabled, record constructors obey the early construction context like value classes. For example, a compact constructor calling `this.toString()` can compile in stable mode yet be rejected when preview is enabled. This is a note about preview mode in the JDK 27 documentation, and does not make JEP 513 a preview feature. To reproduce this specific scenario separately, use `javac --enable-preview --release 27` and run the class with `java --enable-preview`; do not enable preview for ordinary constructor exercises.

```java
record Bag(String contents) {
    public Bag {
        if (contents == null) {
            throw new IllegalArgumentException("null argument: " + this.toString());
        }
    }
}
```

To test JEP 512 on JDK 25+, you can use a compact source file as a short test program:

```java
void main() {
    IO.println("Flexible Constructor Bodies are final in Java 25+");
}
```

Save it as `CheckFeature.java`, then run `javac --release 25 CheckFeature.java` and `java CheckFeature`. `IO` is in `java.lang`; invoke the static method as `IO.println(...)` because static methods of `IO` are not automatically imported into compact source files.

## When Should It Be Used?

Flexible Constructor Bodies are useful when a constructor needs to:

- Validate parameters and throw exceptions before creating the superclass part.
- Normalize input data and pass the result to `super(...)` or `this(...)`.
- Initialize certain subclass fields before the superclass constructor can call an overridden method.

Do not use the prologue to put heavy business logic into constructors. Keep this section brief, clearly identifying which data are merely parameters/locals and which fields are permitted to be assigned. Avoid having superclass constructors call overridable methods; assigning fields before `super(...)` is a tool for handling a necessary scenario, not a reason to design superclass constructors to depend on subclass state.

## Self-Check

1. Starting from which JDK did JEP 513 become an official feature? Is `--enable-preview` needed?
2. Why can `this.id = id` be valid in the prologue while `if (this.id < 0)` is invalid?
3. If a constructor does not write `super(...)`, does validation in the constructor body run before the superclass constructor?
4. When should `this(...)` be used instead of `super(...)` after the prologue?
5. Why should instance methods not be called in an early construction context?
6. Does JEP 512 change constructor initialization rules?

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
- [Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
