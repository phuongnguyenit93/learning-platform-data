# From JEP 447 in Java 22 to Official Flexible Constructor Bodies in JDK 25

Flexible Constructor Bodies allow a constructor to execute certain statements before an explicit `super(...)` or `this(...)` constructor invocation. As a result, a constructor can validate input data, compute arguments, or assign certain fields of the object before the superclass constructor runs.

This feature first appeared as a preview in Java 22, was refined through Java 23 and Java 24, and became an official feature in Java 25. Therefore, when learning Java 22 today, you should understand Java 22 as the starting point of the preview process; the syntax and rules to apply in new projects are the standardized version from Java 25 onward.

## 1. The Problem with the Old Constructor Rule

Before Java 22, an explicit constructor invocation had to be the first statement in a constructor. A subclass constructor therefore could not write validation or data-processing steps as separate statements before `super(...)`:

```java
class PositiveBigInteger extends java.math.BigInteger {
    PositiveBigInteger(long value) {
        if (value <= 0) { // Invalid under the old constructor rule
            throw new IllegalArgumentException("value must be positive");
        }
        super(Long.toString(value));
    }
}
```

Before this feature, developers could still process data inside an argument expression of `super(...)`, such as calling a `static` method to validate and convert the value. However, when logic involved multiple steps, that approach often made constructor expressions hard to read or forced the logic to be extracted into a helper method.

Flexible Constructor Bodies allow appropriate statements to be placed before an explicit constructor invocation. Validation can terminate with an exception right in the subclass constructor; in that case, the superclass constructor is never invoked.

## 2. Progression from Java 22 to Java 25

| Version | JEP | Status and Key Changes |
|---|---|---|
| Java 22 | [JEP 447 – Statements before `super(...)`](https://openjdk.org/jeps/447) | First preview. Allowed statements before an explicit constructor invocation provided those statements do not access the object being initialized. |
| Java 23 | [JEP 482 – Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) | Second preview; renamed to Flexible Constructor Bodies and allowed assigning fields declared in the same class being constructed before the constructor invocation. |
| Java 24 | [JEP 492 – Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) | Third preview; continued refining the specification prior to standardization. |
| Java 25 | [JEP 513 – Flexible Constructor Bodies](https://openjdk.org/jeps/513) | Official feature, no longer in preview. |

Java 22 as well as Java 23/24 required enabling preview when compiling and running programs. From Java 25 onward, source code using Flexible Constructor Bodies does not require the `--enable-preview` flag.

## 3. Prologue, Epilogue, and Early Construction Context

A constructor with an explicit invocation is divided into two parts:

- **Prologue**: statements located before `super(...)` or `this(...)`.
- **Epilogue**: statements located after that invocation.

The prologue together with the argument expressions of the constructor invocation form the **early construction context**. In this context, the current object has not yet completed superclass initialization, so code is restricted in how it accesses the object.

Key rules in Java 25 and later:

1. You can use constructor parameters, local variables, expressions, `static` method calls, and data-validation statements, as long as they do not access the object being initialized.
2. You cannot read fields of the current object, invoke its instance methods, pass the current object as an argument, or access its members via `this`/`super` in an early construction context.
3. There is one intentional exception: the prologue is permitted to **assign values to fields declared in the class being constructed**. You can use simple assignments such as `this.value = value`, but you cannot read that field's value in the prologue.
4. You cannot place a `return` statement in the prologue.
5. A constructor uses `this(...)` to invoke another constructor in the same class; it uses `super(...)` to invoke a constructor of the direct superclass. A constructor without an explicit invocation receives an implicit `super()` call at the beginning; the ordinary statements of that constructor still run after the implicit call.

The third point is an important exception added in the Java 23 preview. It allows a subclass to pre-assign its own fields so that the superclass constructor does not observe the default value of those fields when calling an overridden method.

## 4. Validating Data Before Calling the Superclass Constructor

The following example uses the standardized syntax in Java 25. The constructor validates the value before converting it to a string and passing it to the `BigInteger` constructor:

```java
import java.math.BigInteger;

public class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }

        super(Long.toString(value));
    }
}
```

If `value` is not positive, the constructor throws `IllegalArgumentException` and the `BigInteger(...)` invocation does not occur. If the data is valid, `super(...)` receives the string created from the parameter.

This case aligns with the initial scope of the feature from Java 22: the prologue only works with parameters and data independent of the instance being constructed.

## 5. Assigning Fields Before the Superclass Constructor Runs

Another scenario involves calling an overridable method in the superclass constructor. Consider the example:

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

class ConstructorDemo {
    public static void main(String[] args) {
        new Child(42);
    }
}
```

Output:

```text
42
```

When `Child` is created, the prologue assigns `42` to the field `value` before calling `Parent()`. The `Parent` constructor calls `printValue()`, and dynamic dispatch invokes the overridden version in `Child`. Because the field has already been assigned, the method reads the value `42` instead of the default value `0`.

Without Flexible Constructor Bodies, the implicit `super()` call runs before the statements in the `Child` constructor. In that case, `Parent()` could call `Child.printValue()` before `value` is assigned and receive `0`.

Note: the order of field initialization and class initializers still matters. Instance initializers in the subclass run after the superclass constructor finishes. Therefore, for a non-`final` field, a field initializer or instance initializer can overwrite a value assigned in the prologue. For a `final` field, the compiler still enforces definite assignment rules and disallows invalid assignments. The example above uses a blank `final` field and assigns it only once.

Early field assignment only solves the specific case required by the superclass constructor. Calling an overridable method from a constructor remains an error-prone design: that method may read other subclass fields that have not yet been initialized. Whenever possible, avoid calling overridable methods in a superclass constructor.

## 6. Using a Prologue with `this(...)` in a Record

Flexible Constructor Bodies also apply to `this(...)` invocations. This is useful when a constructor needs to convert or validate data and then delegate to another constructor in the same class.

For a record, a non-canonical constructor must invoke the canonical constructor using `this(...)`; it cannot invoke `super(...)` directly. Validation and computation statements can precede the `this(...)` call:

```java
record Dimensions(int width, int height) {
    Dimensions(String text) {
        String[] parts = text.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected width x height");
        }

        int width = Integer.parseInt(parts[0].trim());
        int height = Integer.parseInt(parts[1].trim());
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }

        this(width, height);
    }
}
```

The constructor takes a string, splits the two dimensions, validates the format and values, and then delegates initialization to the canonical constructor `Dimensions(int, int)`. If the data is invalid, an exception is thrown before the delegated constructor runs.

## 7. Compiling by Java Version

With JDK 25 or later, compile the source code as a standard Java feature:

```bash
javac --release 25 ConstructorDemo.java
java ConstructorDemo
```

If you need to test the exact Java 22 preview stage, use JDK 22 and enable preview in both the compilation and execution steps:

```bash
javac --enable-preview --release 22 ConstructorDemo.java
java --enable-preview ConstructorDemo
```

In Java 22, only use prologue code that does not access the instance, such as parameter validation before `super(...)`. Syntax for assigning fields of the class being constructed before the constructor call was added in JEP 482 in Java 23. For Java 23 and Java 24, replace `22` in the commands above with the corresponding version and keep `--enable-preview` enabled.

## 8. When to Use It

Flexible Constructor Bodies are appropriate when you need to:

- Validate input conditions and fail early before the superclass constructor performs work.
- Normalize or compute complex arguments before calling `super(...)` or `this(...)`.
- Assign certain subclass fields before the superclass constructor runs, especially when the superclass calls an overridable method.
- Validate and convert data before a non-canonical record constructor invokes `this(...)`.

Do not treat the prologue as a place where the entire object can be used. The early construction context still restricts reading fields and calling instance methods. Keep this section short, focused on input parameters, instance-independent computations, and genuinely necessary field assignments.

## 9. Conclusion

JEP 447 introduced the ability to write statements before a constructor invocation into Java 22 as a preview. JEP 482 expanded that capability by allowing assignments to fields of the class being constructed; JEP 492 continued the preview in Java 24; and JEP 513 standardized the feature in Java 25.

When developing with modern Java, use the official rules from Java 25 onward. Examples that only validate parameters can run from the Java 22 preview stage, while examples that assign fields before `super(...)` require at least the Java 23 preview or the official Java 25 release.

## References

- [JEP 447 – Statements before `super(...)` (Java 22 Preview)](https://openjdk.org/jeps/447)
- [JEP 482 – Flexible Constructor Bodies (Second Preview, Java 23)](https://openjdk.org/jeps/482)
- [JEP 492 – Flexible Constructor Bodies (Third Preview, Java 24)](https://openjdk.org/jeps/492)
- [JEP 513 – Flexible Constructor Bodies (Java 25)](https://openjdk.org/jeps/513)
- [Java Language Changes by Release – Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)
- [Flexible Constructor Bodies – Java SE 26 Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html)
