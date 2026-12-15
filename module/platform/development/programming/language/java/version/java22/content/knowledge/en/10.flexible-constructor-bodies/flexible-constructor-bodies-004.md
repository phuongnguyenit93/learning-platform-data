# Using Local Variables and Shared Computations to Prepare Constructor Arguments

Flexible Constructor Bodies allow writing statements before an explicit `super(...)` or `this(...)` constructor invocation. As a result, a constructor can normalize data, parse strings, compute intermediate values, and check conditions before passing the prepared arguments to a superclass constructor or another constructor in the same class.

When multiple processing steps are needed, reusable computations should be placed into `static` methods and their results stored in local variables. This ensures each argument is computed once, clarifies the validation order, and avoids calling instance methods when the current object is not yet fully initialized.

Flexible Constructor Bodies were first previewed in Java 22 (JEP 447), previewed a second time in Java 23 (JEP 482), previewed a third time in Java 24 (JEP 492), and became an official language feature in Java 25 via JEP 513. On JDK 25 and JDK 27, this syntax is stable and does not require `--enable-preview`. JDK 27 is the latest feature release as of 25-11-2026; JDK 25 is the latest LTS.

## 1. Prologue and Early Construction Context

The statements located before an explicit constructor invocation are called the **prologue**. The part located after that invocation is the **epilogue**.

```java
class Child extends Parent {
    Child(String rawValue) {
        String normalized = normalize(rawValue); // Prologue
        int value = parse(normalized);             // Prologue
        super(value);                              // Constructor invocation
        logCreated(value);                         // Epilogue
    }

    private static String normalize(String value) { /* ... */ }
    private static int parse(String value) { /* ... */ }
    private void logCreated(int value) { /* ... */ }
}
```

The prologue and the argument expressions of `super(...)` or `this(...)` form the **early construction context**. At that point, the superclass constructor has not yet completed. Therefore, Java allows processing data that is independent of the instance being created, while restricting access to that instance itself.

Tasks well-suited to the prologue:

- Declaring and assigning local variables.
- Performing computations on constructor parameters and local variables.
- Calling `static` methods to normalize, parse, or validate data.
- Creating independent helper objects, such as `BigInteger`, `Path`, or an array of parsed results.
- Throwing an exception if data is invalid; in that case, the `super(...)` or `this(...)` call does not occur.

## 2. Access Rules in the Prologue

The early construction context does not allow using the instance being created as a ready object.

| Allowed | Disallowed |
|---|---|
| Reading constructor parameters. | Reading instance fields of `this` or of a superclass. |
| Reading/writing local variables. | Calling instance methods on the object being constructed. |
| Calling `static` methods. | Using `this` as an expression or passing `this` as an argument. |
| Calling methods on a parameter or an independent object. | Accessing members of `super` or using `super` as an expression. |
| Using expressions, conditionals, and throwing exceptions. | Calling instance methods without an explicit `this` that implicitly access the current object. |

Invalid example:

```java
class Account extends BaseAccount {
    private String code;

    Account(String rawCode) {
        String normalized = rawCode.strip();

        // Invalid: reading/writing instance state before super(...).
        if (code != null) {
            throw new IllegalStateException();
        }

        // Invalid: instance method on an uninitialized object.
        validateCode(normalized);

        super(normalized);
    }

    private void validateCode(String value) { }
}
```

Move instance-independent validation logic into a `static` method:

```java
class Account extends BaseAccount {
    Account(String rawCode) {
        String normalized = normalizeAndValidate(rawCode);
        super(normalized);
    }

    private static String normalizeAndValidate(String rawCode) {
        String value = java.util.Objects.requireNonNull(rawCode).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Account code must not be blank");
        }
        return value;
    }
}
```

A `static` method has no `this` receiver. Therefore, it can process parameters and return results for the prologue to use as constructor arguments. This method must not rely on the instance being constructed via an indirect call path.

### Intentional Exception: Assigning Fields of the Class Being Constructed

JEP 482 added the ability to assign fields declared in the class currently being constructed before calling the superclass constructor. This is a simple assignment to initialize the field; the prologue still cannot read that field's value. This rule is useful when the superclass constructor calls an overridable method and the overridden method reads a subclass field.

Example:

```java
class Parent {
    Parent() {
        printValue();
    }

    void printValue() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    private final int value;

    Child(int value) {
        this.value = value;
        super();
    }

    @Override
    void printValue() {
        System.out.println(value);
    }
}
```

The `value` field is assigned before `super()`, so the overridden call from the `Parent` constructor sees the assigned value. This exception exists to support field initialization; it does not allow the prologue to read fields or call instance methods.

## 3. Preparing `super(...)` Arguments with Local Variables and Shared Static Methods

Suppose we need to construct a positive large integer from either a string or a `long` input. Both constructors need to share the same parsing and validation logic.

```java
import java.math.BigInteger;
import java.util.Objects;

public final class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(String rawValue) {
        String normalized = normalize(rawValue);
        BigInteger parsed = parsePositive(normalized);
        super(parsed.toString());
    }

    public PositiveBigInteger(long rawValue) {
        BigInteger parsed = parsePositive(Long.toString(rawValue));
        super(parsed.toString());
    }

    private static String normalize(String rawValue) {
        return Objects.requireNonNull(rawValue, "rawValue").strip();
    }

    private static BigInteger parsePositive(String decimal) {
        BigInteger value = new BigInteger(decimal);
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("Value must be positive");
        }
        return value;
    }
}
```

Both constructors share `parsePositive(...)`. The string constructor also calls `normalize(...)` to strip leading/trailing whitespace before parsing. Each intermediate result is stored in a local variable and then passed to `super(...)`.

Execution order of the string constructor:

1. `normalize(rawValue)` checks for null and normalizes the string.
2. `parsePositive(normalized)` creates a `BigInteger` and verifies that the value is positive.
3. `super(parsed.toString())` passes the normalized decimal string to the `BigInteger` constructor.

If the input is null, not a valid integer, or not positive, an exception is thrown in the prologue and the `BigInteger` constructor has not run. The `long` constructor also shares `parsePositive`, so validation rules are not duplicated in multiple places.

## 4. Preparing Multiple Arguments and Invoking `this(...)`

Flexible Constructor Bodies also allow performing multiple computations before a `this(...)` invocation. This is useful when a constructor receives combined data, splits it into separate values, and delegates to the primary constructor.

For example, the `Dimensions` class supports three ways of initialization: from a string `"12x8"`, from two separate strings, or from two integers.

```java
import java.util.Objects;

public final class Dimensions {
    private final int width;
    private final int height;

    public Dimensions(String dimensions) {
        String[] parts = splitDimensions(dimensions);
        int parsedWidth = parsePositive(parts[0]);
        int parsedHeight = parsePositive(parts[1]);
        this(parsedWidth, parsedHeight);
    }

    public Dimensions(String width, String height) {
        int parsedWidth = parsePositive(width);
        int parsedHeight = parsePositive(height);
        this(parsedWidth, parsedHeight);
    }

    public Dimensions(int width, int height) {
        this.width = requirePositive(width);
        this.height = requirePositive(height);
    }

    private static String[] splitDimensions(String raw) {
        String value = Objects.requireNonNull(raw, "dimensions").strip();
        String[] parts = value.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected format: width x height");
        }
        return parts;
    }

    private static int parsePositive(String raw) {
        int value = Integer.parseInt(
            Objects.requireNonNull(raw, "dimension").strip()
        );
        return requirePositive(value);
    }

    private static int requirePositive(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Dimension must be positive");
        }
        return value;
    }

    public int width() {
        return width;
    }

    public int height() {
        return height;
    }
}
```

The first two constructors use local variables to compute `parsedWidth` and `parsedHeight`, then call `this(parsedWidth, parsedHeight)`. The third constructor is the single place that assigns fields and enforces the object's invariants. The `static` methods share parsing and validation across both initialization paths.

Usage example:

```java
Dimensions fromCombinedText = new Dimensions("12x8");
Dimensions fromSeparateText = new Dimensions("12", "8");
Dimensions fromNumbers = new Dimensions(12, 8);

System.out.println(fromCombinedText.width()); // 12
System.out.println(fromSeparateText.height()); // 8
```

A `this(...)` constructor delegates initialization to another constructor in the same class. The invoked constructor continues to be responsible for calling the superclass constructor. A constructor has at most one constructor invocation; you cannot call both `this(...)` and `super(...)` in the same constructor body.

## 5. How to Organize Shared Computations

When preparing arguments, break logic into clearly named steps:

| Step | Question | How to Organize |
|---|---|---|
| Normalization | Does the data have whitespace, formatting, or alternative representations? | `static normalize...(...)` method. |
| Parsing | Does a string need to be converted into a number, date, path, or domain type? | `static parse...(...)` method. |
| Validation | Do the arguments satisfy conditions for the constructor to proceed? | `static require...(...)` or `validate...(...)` method. |
| Combination | What values does the target constructor need and in what order? | Assign each result to a local variable and pass them into `super(...)`/`this(...)`. |

A helper can return a small object holding multiple prepared values if the logic is complex. However, do not create an overly heavy abstraction for a simple conversion. The goal is to make the processing order and validity conditions easy to read.

For example, if both a normalized name and a numeric code need to be computed:

```java
private static PreparedInput prepare(String rawName, String rawCode) {
    String name = normalizeName(rawName);
    int code = parseCode(rawCode);
    validatePair(name, code);
    return new PreparedInput(name, code);
}

private record PreparedInput(String name, int code) { }
```

In the constructor, you can receive the result from the helper and pass its components to `super(...)` or `this(...)`. Helper objects are created from parameters and independent data; you cannot create or access members of the instance being constructed in the prologue.

## 6. What Happens If a Computation Fails?

The prologue can complete abruptly, such as by throwing `IllegalArgumentException`, `NullPointerException`, or a parsing exception. In that case, the constructor invocation has not been executed and the superclass constructor does not run.

This is a useful property when data must be rejected early:

```java
class PortAddress extends BaseAddress {
    PortAddress(String host, String portText) {
        String normalizedHost = normalizeHost(host);
        int port = parsePort(portText);
        super(normalizedHost, port);
    }

    private static String normalizeHost(String host) {
        String value = java.util.Objects.requireNonNull(host).strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Host must not be blank");
        }
        return value;
    }

    private static int parsePort(String rawPort) {
        int port = Integer.parseInt(rawPort.strip());
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Port out of range");
        }
        return port;
    }
}
```

In the example, `BaseAddress` is only invoked after both host and port have been normalized, parsed, and validated. If a step fails, the superclass constructor does not receive invalid data.

## 7. Common Mistakes When Writing a Prologue

| Mistake | Why It Is Wrong or Hard to Maintain | Fix |
|---|---|---|
| Calling an instance method to normalize data | Instance methods require the current object, which is not ready yet. | Move independent logic to a `static` method. |
| Reading a field to supply a `super(...)` argument | Instance fields cannot be read in an early construction context. | Compute from parameters or local variables. |
| Computing the same value multiple times in the argument list | May duplicate work or produce inconsistent results if the function has side effects. | Compute once into a local variable and pass that variable. |
| Duplicating the same validation rules across multiple constructors | Overloads can drift in rules over time. | Use a `static` helper or a shared target constructor via `this(...)`. |
| Calling `this(...)` and then calling `super(...)` | A constructor cannot contain both explicit invocations. | The current constructor calls `this(...)`; the delegated constructor calls `super(...)`. |
| Using a `static` helper that relies on mutable static state | Results may depend on shared state and be hard to control. | Pass all necessary data via parameters and keep helpers pure where appropriate. |
| Assuming every statement is allowed in a prologue | Early construction context still enforces instance access restrictions and definite assignment rules. | Operate only on parameters, local variables, independent data, and permitted field assignments. |

## 8. Compiling with Current JDKs

Flexible Constructor Bodies are a stable Java language feature starting in JDK 25. You can compile the examples with JDK 25 or JDK 27 without enabling preview:

```bash
javac --release 25 -d out src/PositiveBigInteger.java src/Dimensions.java
```

If the project uses JDK 27 as both compiler and runtime:

```bash
javac --release 27 -d out src/PositiveBigInteger.java src/Dimensions.java
java -cp out demo.Main
```

Do not use `--enable-preview` for Flexible Constructor Bodies. JDK 27 has another preview language feature, **Primitive Types in Patterns, `instanceof`, and `switch` (JEP 532, Fifth Preview)**. If a separate program uses that feature, preview must be enabled in both steps:

```bash
javac --enable-preview --release 27 -d out src/PreviewPatternDemo.java
java --enable-preview -cp out demo.PreviewPatternDemo
```

The examples in this article do not use JEP 532 and therefore do not need these preview flags. Do not treat preview code from Java 22, 23, or 24 as current syntax: those stages are purely historical before JEP 513 became final in Java 25.

## 9. Checklist for Preparing Constructor Arguments

- Decide whether the constructor will call `super(...)` or `this(...)`.
- Separate normalization, parsing, and validation into readable steps.
- Use local variables to store results that will be passed to the target constructor.
- Reuse computations through `static` helpers instead of calling instance methods.
- Ensure helpers do not indirectly access the instance being constructed.
- Assign fields of the class being constructed in the prologue only when there is a clear reason; do not read those fields before the constructor invocation.
- Place the `super(...)` or `this(...)` call after the preparation steps.
- Keep operations requiring `this` in the epilogue, after the constructor invocation.
- Use JDK 25+ and do not enable preview for Flexible Constructor Bodies.

## 10. Conclusion

Flexible Constructor Bodies help constructors prepare data before invoking a superclass constructor or another constructor in the same class. Local variables hold intermediate results; `static` helpers consolidate reusable normalization, parsing, and validation steps; finally, the constructor passes the prepared values via `super(...)` or `this(...)`.

The core restriction remains the early construction context: the instance being constructed cannot yet be read or used. By keeping the prologue independent of `this` and letting a single target constructor take responsibility for final state initialization, constructor code becomes easier to read with less duplicated logic. This syntax has been stable since Java 25 and continues to apply on JDK 27.

## References

- [JEP 513 – Flexible Constructor Bodies (Java 25)](https://openjdk.org/jeps/513)
- [JEP 492 – Flexible Constructor Bodies (Third Preview, Java 24)](https://openjdk.org/jeps/492)
- [JEP 482 – Flexible Constructor Bodies (Second Preview, Java 23)](https://openjdk.org/jeps/482)
- [JEP 447 – Statements before `super(...)` (Preview, Java 22)](https://openjdk.org/jeps/447)
- [Flexible Constructor Bodies – Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Changes by Release – Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [JEP 532 – Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview, Java 27)](https://openjdk.org/jeps/532)
