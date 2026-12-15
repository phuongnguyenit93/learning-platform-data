# Flexible Constructor Bodies in Java: Preparing an Object Before Calling `super()` or `this()`

Flexible Constructor Bodies allow placing certain statements before an explicit `super(...)` or `this(...)` invocation in a constructor. As a result, a constructor can validate parameters, compute arguments for the superclass constructor, or pre-assign certain fields of the current class itself.

This is a Java language feature, not a new library. The feature remains in use in modern Java and became official syntax starting in JDK 25.

## 1. Status by Java Version

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 447 – Statements before `super(...)` | First preview; the initial name emphasized placing statements before `super(...)`. |
| Java 23 | JEP 482 – Flexible Constructor Bodies | Second preview; renamed and allowed assigning fields of the current class before an explicit constructor invocation. |
| Java 24 | JEP 492 – Flexible Constructor Bodies | Third preview. |
| Java 25 | JEP 513 – Flexible Constructor Bodies | Official, no longer preview. |

Therefore, for new development, use JDK 25 or later and treat this as standard Java syntax. There is no need to enable `--enable-preview` to use the feature on JDK 25+. If a project still sets its language level to Java 23, this feature remains in preview status for that release; a preview feature should not be treated as a stable compatibility contract for new source code.

## 2. The Problem with Traditional Constructor Initialization Order

Before Flexible Constructor Bodies, the `super(...)` or `this(...)` invocation had to appear at the beginning of a constructor. If no explicit invocation was written, Java automatically inserted `super()` before the statements in the constructor body.

This ordering can create a subtle situation in inheritance:

1. Java allocates the object and assigns default values to its fields, such as `0`, `false`, or `null`.
2. The superclass constructor runs before the subclass constructor.
3. If the superclass constructor calls an overridable method, the overridden version in the subclass may execute while the subclass's fields still hold their default values.

For example, `Parent` calls the `label()` method in its constructor. `Child` overrides that method and reads the `label` field:

```java
abstract class Parent {
    Parent() {
        System.out.println("Parent sees: " + label());
    }

    abstract String label();
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        this.label = label;
    }

    @Override
    String label() {
        return label;
    }
}
```

When creating `new Child("Ada")`, the implicit `super()` runs before the assignment `this.label = label`. Therefore, `Parent` calls `Child`'s version of `label()` while the field is still `null`.

Flexible Constructor Bodies allow assigning an appropriate field before invoking the superclass constructor, thereby addressing this specific situation.

## 3. Structure of a Flexible Constructor Body

A constructor can be divided into three parts:

```java
Child(String input) {
    // Prologue: only parameters, local variables, and assignable blank fields may be used
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("input must not be blank");
    }
    this.value = input.strip();

    super();

    // Epilogue: instance state can now be used
    initializeAfterSuper();
}
```

- **Prologue** is the section before `super(...)` or `this(...)`.
- **Explicit constructor invocation** is the explicit `super(...)` or `this(...)` call.
- **Epilogue** is the section after that invocation.
- **Early construction context** consists of the prologue and the argument expressions of the explicit constructor invocation. These expressions are subject to restrictions on accessing the object being created.

An important point is that the constructor invocation must still be present exactly once if you want to have a prologue. If the explicit invocation is omitted, Java inserts an implicit `super()` at the beginning; the statements in the constructor body then still run after the superclass constructor.

## 4. Validating Data and Preparing Arguments for the Superclass Constructor

A direct application is rejecting invalid data before initializing the superclass portion. The prologue can also compute the value to be passed to `super(...)`.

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

In this example, the condition is checked before the `BigInteger(String)` constructor runs. If the parameter is invalid, the constructor throws an exception right in the prologue. If valid, the expression `Long.toString(value)` produces the argument for the superclass constructor.

The prologue can also declare local variables to avoid repeating computations:

```java
class TextBase {
    TextBase(String value) {
        System.out.println("Received: " + value);
    }
}

final class NormalizedChild extends TextBase {
    NormalizedChild(String rawValue) {
        if (rawValue == null || rawValue.isBlank()) {
            throw new IllegalArgumentException("value must not be blank");
        }

        String normalized = rawValue.strip();
        super(normalized);
    }
}
```

Computations in the prologue must rely on parameters, local variables, `static` members, or valid external data. You cannot read fields of the object currently being created to compute arguments for `super(...)`.

## 5. Assigning Fields of the Current Class Before Calling `super(...)`

The capability added in the Java 23 preview allows a constructor to assign uninitialized (blank) fields of the same class before calling the superclass constructor. This is what helps handle situations where the superclass constructor invokes an overridden method.

```java
abstract class Parent {
    Parent() {
        System.out.println("Parent sees: " + label());
    }

    abstract String label();
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }

        this.label = label.strip();
        super();
    }

    @Override
    String label() {
        return label;
    }

    public static void main(String[] args) {
        new Child("Ada");
    }
}
```

Output:

```text
Parent sees: Ada
```

The statement `this.label = label.strip()` executes before `super()`. When the `Parent` constructor calls `label()`, `Child`'s `label` field already has a value.

This pre-assignment permission has limits: the field must be declared in the very class containing the constructor and must not have an initializer at its declaration. The assignment must be a simple direct assignment, such as `this.label = label`. Expressions that need to read the old value, such as `this.count++`, `this.count += 1`, or `this.count = this.count + 1`, are invalid in an early construction context.

## 6. Using `this(...)` to Delegate to Another Constructor

Flexible Constructor Bodies also allow placing statements before a `this(...)` invocation. This approach is useful when a constructor needs to parse, normalize, or validate input data and then pass the result to another constructor.

```java
record Size(int width, int height) {
    Size(String widthText, String heightText) {
        int parsedWidth = Integer.parseInt(widthText);
        int parsedHeight = Integer.parseInt(heightText);

        if (parsedWidth <= 0 || parsedHeight <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this(parsedWidth, parsedHeight);
    }
}
```

The constructor taking strings converts the data into numbers and checks the condition before calling the record's canonical constructor with `this(...)`. If parsing or validation fails, the canonical constructor is not invoked.

For a constructor delegating via `this(...)`, the invoked constructor remains responsible for completing the initialization chain, including calling the superclass constructor. Do not write another `super(...)` invocation in the same constructor that already calls `this(...)`.

## 7. What Is Allowed and Disallowed in the Prologue

The early construction context is restricted to prevent using the object while the superclass part has not yet been initialized. The following table summarizes common cases:

| Operation before `super(...)` or `this(...)` | Allowed? | Notes |
| --- | --- | --- |
| Checking constructor parameters | Yes | Can throw an exception if the data is invalid. |
| Declaring and using local variables | Yes | Local variables can hold intermediate results. |
| Computing arguments from parameters or local variables | Yes | Used to prepare arguments for `super(...)` or `this(...)`. |
| Calling `static` methods | Yes | The method must not access the object being created. |
| Directly assigning a blank field of the current class | Yes | For example, `this.id = id`; does not read the field's old value. |
| Reading `this.field` or an instance field by simple name | No | The object has not yet passed the superclass constructor call. |
| Calling an instance method of the object being created | No | Includes method calls without an explicit `this`. |
| Reading a field or calling a method via `super` | No | Superclass members are not ready to be accessed. |
| Assigning a field inherited from a superclass | No | Pre-assignment permission applies only to fields declared in the current class. |
| Pre-assigning a field that already has an initializer | No | A field with an initializer is initialized in the phase after the superclass constructor call. |

Examples of invalid expressions:

```java
Child(String value) {
    System.out.println(this.label); // Cannot read an instance field
    validate();                     // Cannot call an instance method
    this.count++;                   // Cannot read and then update a field
    super();
}
```

Even the arguments to `super(...)` and `this(...)` belong to the early construction context. Therefore, an expression such as `super(this.label)` is invalid.

## 8. Initialization Order and Limits to Remember

For a constructor calling `super(...)`, the general order is:

1. Memory for the object is allocated; fields receive default values.
2. The prologue runs. This is where parameters can be validated, data computed, and eligible blank fields of the current class assigned.
3. The superclass constructor is invoked via `super(...)`.
4. After the superclass constructor completes, instance initializers and instance initializer blocks of the current class run.
5. The epilogue runs.

This explains why Java only allows pre-assigning fields without an initializer: an initializer running after `super(...)` could overwrite the value assigned in the prologue. With a `this(...)` invocation, the delegated constructor executes the initialization chain; after it returns, the remainder of the delegating constructor continues running.

Flexible Constructor Bodies do not make `this` freely usable before `super(...)`. The exception allowing field assignment is intentional and very narrow. Do not use the prologue to build up a large portion of object state or invoke code with hard-to-control side effects.

In particular, calling an overridable method from a superclass constructor remains a risky design. Flexible Constructor Bodies can help make some required fields ready before that call, but other fields and initializers of the subclass have still not run. Whenever possible, avoid calling overridable methods in constructors; if unavoidable, keep the called method simple and clearly define the minimal state it requires.

## 9. When to Apply

- **Validating before superclass initialization:** reject bad parameters before the superclass constructor performs work or produces side effects.
- **Preparing arguments:** normalize strings, convert types, or compute values passed to `super(...)`.
- **Protecting required fields before dynamic dispatch:** assign a blank field of the subclass before the superclass constructor calls an overridden method.
- **Normalizing constructor overloads:** process input data before delegating via `this(...)`.

Keep the prologue short, readable, and dependent only on validly accessible input data. If you need to read many fields, call multiple instance methods, or set up a complex state graph, reconsider the inheritance design and initialization responsibilities of the classes.

## 10. Compilation and Current Compatibility

With JDK 25 or later, code using Flexible Constructor Bodies can be compiled as ordinary Java code. For example, when using JDK 25 to check Java 25 compatibility:

```bash
javac --release 25 PositiveBigInteger.java
```

The `--enable-preview` flag is not needed for JEP 513 on Java 25+. If you need to release a library for multiple Java levels, set the minimum source/release level matching the runtime version your application supports; code with a flexible constructor body cannot be compiled as standard Java syntax for a Java 23 target.

## References

- [JEP 513 – Flexible Constructor Bodies](https://openjdk.org/jeps/513): official version starting in Java 25.
- [JEP 482 – Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482): changes in the Java 23 preview.
- [JEP 492 – Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): the Java 24 preview.
- [Oracle Java 26 Language Guide – Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): syntax, early construction context, access restrictions, and current examples.
- [Oracle Java 25 – Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms JEP 513 became an official feature in Java 25.
