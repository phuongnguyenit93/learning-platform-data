# Boxing, unboxing, and the `null` case

Boxing and unboxing are conversions between primitive types and their corresponding wrapper classes. They remain stable Java rules and appear frequently in collections, APIs accepting reference types, arithmetic expressions, and pattern matching with reference types. A key point to watch is that a wrapper is a reference and can hold `null`, whereas a primitive type has no `null` value. When Java automatically unboxes a `null` wrapper, the program throws `NullPointerException`.

**Distinguish wrapper patterns from Primitive Types in Patterns.** A pattern like `instanceof Integer i` checks an `Integer` object; it does not automatically turn a `Long`, `Double`, or `null` into an `int`. The feature extending pattern matching to primitive types was in preview from Java 23 to Java 27, but OpenJDK decided to stop development and remove that feature from JDK 28. Therefore, current practice focuses on standard boxing/unboxing, reference patterns, and explicit `null` handling.

## 1. Eight pairs of primitive types and wrappers

Java has eight primitive types that are not reference types. Each has a corresponding wrapper class in `java.lang`:

| Primitive type | Wrapper | Method to extract primitive value |
|---|---|---|
| `boolean` | `Boolean` | `booleanValue()` |
| `byte` | `Byte` | `byteValue()` |
| `short` | `Short` | `shortValue()` |
| `char` | `Character` | `charValue()` |
| `int` | `Integer` | `intValue()` |
| `long` | `Long` | `longValue()` |
| `float` | `Float` | `floatValue()` |
| `double` | `Double` | `doubleValue()` |

A primitive type stores a value within the type's value domain. A wrapper is an immutable object that can be passed as a reference, stored in a collection, and hold `null`. A wrapper is not a primitive with an extra empty state; they are two distinct value categories with different type rules.

## 2. Boxing and unboxing

**Boxing** converts a primitive value into its corresponding wrapper. **Unboxing** extracts the primitive value from its corresponding wrapper. Java performs these two conversions explicitly through methods such as `Integer.valueOf` and `intValue`, or automatically in language-permitted contexts.

```java
final class BoxingExample {
    static void demonstrate() {
        int count = 42;

        // Explicit boxing
        Integer boxedExplicitly = Integer.valueOf(count);

        // Autoboxing: compiler inserts boxing conversion
        Integer boxedAutomatically = count;

        // Explicit unboxing
        int first = boxedExplicitly.intValue();

        // Auto-unboxing: compiler inserts unboxing conversion
        int second = boxedAutomatically;
    }
}
```

These conversions commonly occur in the following places:

| Context | Example | Conversion |
|---|---|---|
| Assigning primitive to wrapper | `Integer n = 10;` | Boxing |
| Assigning wrapper to primitive | `int n = boxed;` | Unboxing |
| Passing primitive to wrapper parameter | `acceptInteger(10);` with `acceptInteger(Integer)` | Boxing |
| Passing wrapper to primitive parameter | `acceptInt(boxed);` with `acceptInt(int)` | Unboxing |
| Arithmetic with wrappers | `Integer total = boxed + 1;` | Unboxing to compute, then boxing the result if needed |
| Using `Boolean` as a condition | `if (enabled) { ... }` | Unboxing to `boolean` |

A collection example shows why boxing still occurs even when syntax looks primitive-like:

```java
import java.util.ArrayList;
import java.util.List;

final class CollectionBoxingExample {
    static void demonstrate() {
        List<Integer> scores = new ArrayList<>();
        scores.add(95); // int 95 is boxed into Integer

        int firstScore = scores.get(0); // Integer is unboxed into int
    }
}
```

Generic type arguments must be reference types, so `List<int>` is invalid; `List<Integer>` is the standard representation. For high-volume numeric processing, consider `int[]`, `IntStream`, `LongStream`, or `DoubleStream` to keep data in primitive form and avoid unnecessary boxing. If a collection can contain `null`, `int firstScore = scores.get(0)` can also throw `NullPointerException` when unboxing that element.

### Boxing does not guarantee creating a new object

Do not rely on wrapper identity after boxing. The specification guarantees that certain boxing results of constant expressions within specified ranges use references comparable with `==`: `true`/`false`, characters with code values from `0` to `127`, and integer values from `-128` to `127`. Implementations are permitted to cache additional values. Consequently, the same numeric value may share an object in some cases, yet programs must not assume every boxing creates a new object or that every wrapper with the same value shares identity.

```java
final class WrapperIdentityExample {
    public static void main(String[] args) {
        Integer a = 1000;
        Integer b = 1000;

        System.out.println(a.equals(b)); // true: compares values
        System.out.println(a == b);      // Do not use to compare numeric values
    }
}
```

Use `equals`, `Objects.equals`, or convert to a primitive after ensuring the reference is non-null. `==` between two wrapper references checks identity. If one operand of a numeric comparison is primitive, Java can unbox the wrapper; in that case, a `null` wrapper can trigger `NullPointerException`.

## 3. Why does unboxing `null` throw `NullPointerException`?

A wrapper can hold a `null` reference. Unboxing must read the primitive value from the wrapper object, but there is no object on which to invoke the corresponding method when the reference is `null`. Per JLS §5.1.8, unboxing a `null` reference throws `NullPointerException`.

```java
final class UnboxingNullExample {
    public static void main(String[] args) {
        Integer quantity = null;

        int value = quantity;       // NullPointerException
        int next = quantity + 1;    // NullPointerException
        boolean positive = quantity > 0; // NullPointerException
    }
}
```

The error does not necessarily happen on an assignment line. It can arise indirectly in:

- Arithmetic or numeric comparison expressions (`+`, `-`, `*`, `<`, `>=`, ...).
- `if`, `while` conditions, or logical operators when an expression has type `Boolean`.
- Method or constructor parameters with primitive types when the argument is a wrapper.
- Conditional expressions or `switch` statements with conversion rules that cause the wrapper to unbox.
- Reading a collection element or `Map.get` result and assigning it directly to a primitive variable.

Example with `Boolean`:

```java
final class BooleanUnboxingExample {
    public static void main(String[] args) {
        Boolean enabled = null;

        if (enabled) { // Auto-unboxing to boolean; throws NullPointerException
            System.out.println("Enabled");
        }
    }
}
```

This is a runtime error, not a compile-time error. The compiler knows `Boolean` can be unboxed to `boolean`, but cannot always know at compile time whether the reference value at runtime will be `null`.

## 4. Handling null before unboxing

When `null` carries business meaning, handle that state before converting to primitive. If `null` represents invalid data, reject early with a clear message. If `null` represents "no value," choose an appropriate way to represent absence.

### Checking null and picking a default value

```java
static int quantityOrZero(Integer quantity) {
    if (quantity == null) {
        return 0;
    }
    return quantity; // Safe unboxing because the null branch is already handled
}
```

The ternary operator can also be used after checking:

```java
Integer supplied = null;
int quantity = supplied == null ? 0 : supplied;
```

Use a default value only when business rules genuinely treat "no data" as equivalent to that value. Do not automatically turn `null` into `0`, `false`, or a sentinel value if doing so erases the distinction between "unknown," "not provided," and "zero."

### Rejecting null right at the API boundary

If a method requires a value, check explicitly:

```java
import java.util.Objects;

final class RequireNonNullExample {
    static int increment(Integer value) {
        int actual = Objects.requireNonNull(value, "value must not be null");
        return actual + 1;
    }
}
```

`Objects.requireNonNull` returns the reference if non-null and throws `NullPointerException` with the chosen message if null. After the check, assigning to `int` performs safe unboxing. This makes the method contract easier to understand than letting an error surface in a calculation far below.

### Using Boolean explicitly

If a `Boolean` has three business states (`true`, `false`, `null`), handle all three:

```java
static void process(Boolean approved) {
    if (Boolean.TRUE.equals(approved)) {
        System.out.println("Approved");
    } else if (Boolean.FALSE.equals(approved)) {
        System.out.println("Rejected");
    } else {
        System.out.println("No decision supplied");
    }
}
```

`Boolean.TRUE.equals(approved)` and `Boolean.FALSE.equals(approved)` do not unbox `approved`, so they are null-safe. If null means the same as false in the business domain, you can use `Boolean.TRUE.equals(approved)` alone; document that meaning clearly in the variable name or API docs.

### Using OptionalInt when an int result may be absent

For a method returning an `int` result that might not exist, `OptionalInt` is a specialized type stable since Java 8:

```java
import java.util.OptionalInt;

final class OptionalIntExample {
    static OptionalInt findPort(String name) {
        if ("http".equals(name)) {
            return OptionalInt.of(80);
        }
        return OptionalInt.empty();
    }

    public static void main(String[] args) {
        int port = findPort("http").orElse(8080);
        System.out.println(port);
    }
}
```

`OptionalInt` represents the presence or absence of an `int` value without needing `Integer null` as an absence signal. Similarly, Java provides `OptionalLong` and `OptionalDouble`. `OptionalInt` is primarily suited as a return type when you genuinely need to express "no result"; the `OptionalInt` variable itself should also never be `null`.

## 5. Boxing, unboxing, and stable pattern matching

Pattern matching with reference types is a stable mechanism useful for inspecting wrappers without manual casting. Pattern `instanceof` was finalized in Java 16; pattern matching for `switch` was finalized in Java 21.

### `instanceof` with wrapper patterns

```java
final class WrapperPatternExample {
    static int readInteger(Object value, int fallback) {
        if (value instanceof Integer number) {
            return number; // number is non-null; safe unboxing
        }
        return fallback;
    }
}
```

If `value` is `null`, the expression `value instanceof Integer number` evaluates to `false`; it does not throw `NullPointerException` and does not initialize the pattern variable `number`. When matched, `number` is a non-null `Integer` reference. When `return number` converts to the `int` return type, Java unboxes that reference safely.

A wrapper pattern checks the runtime type of the object. For example, an object holding `Long` does not match `Integer`, even if its value fits in the `int` range. There is no implicit numeric conversion from `Long` to `Integer` in a reference type pattern:

```java
Object value = Long.valueOf(42L);

if (value instanceof Integer number) {
    // Does not run: actual object is Long
}
```

If you want to accept multiple numeric types, explicitly write each case and conversion policy, including overflow handling:

```java
final class ExplicitNumberConversionExample {
    static int toInt(Object value) {
        if (value instanceof Integer number) {
            return number;
        }
        if (value instanceof Long number) {
            return Math.toIntExact(number);
        }
        throw new IllegalArgumentException("Expected Integer or in-range Long");
    }
}
```

`Math.toIntExact` throws `ArithmeticException` if `long` lies outside the `int` range; this avoids silently truncating bits like `(int) longValue`.

### Pattern switch and the `case null` label

With a pattern switch on a reference-type selector, null can be handled with a `case null` label:

```java
final class WrapperSwitchExample {
    static String describe(Object value) {
        return switch (value) {
            case null -> "missing";
            case Integer number -> "Integer: " + number;
            case Long number -> "Long: " + number;
            default -> "other type";
        };
    }
}
```

This is stable pattern switch usage since Java 21. The `case null` branch handles a null reference before type patterns run. The pattern `case Integer number` matches only a non-null `Integer` object; if a primitive is needed, the variable `number` can be unboxed inside that branch.

A common misconception: `default` does not automatically catch `null`. If the selector is null and the switch has no `case null` label, the switch throws `NullPointerException`, even when `default` or a broad type pattern like `case Object obj` is present. You can write `case null, default` to combine null and all remaining values into one branch when business logic does not need to distinguish them.

With a selector of type `Byte`, `Short`, `Character`, or `Integer` in traditional constant-switch syntax, Java unboxes the selector to inspect the primitive value. If the selector is `null`, the switch throws `NullPointerException`. When distinguishing null is required, use a pattern switch with `case null` or check for null before the switch.

## 6. Common wrapper comparison mistakes

Two expressions that look similar have different semantics:

```java
final class WrapperComparisonExample {
    static void demonstrate() {
        Integer left = 1000;
        Integer right = 1000;

        boolean sameReference = left == right; // Compares identity
        boolean sameValue = left.equals(right); // Compares wrapper value
        boolean equalsPrimitive = left == 1000; // Unboxes left then compares numbers
    }
}
```

`left == right` compares two references. The result is not a numeric value comparison and must not rely on wrapper caching to behave correctly. `left.equals(right)` compares values but throws `NullPointerException` if `left` is null. `Objects.equals(left, right)` is the null-safe option when comparing two wrappers.

```java
import java.util.Objects;

final class NullSafeComparisonExample {
    static boolean compare(Integer left, Integer right) {
        return Objects.equals(left, right); // null-safe
    }
}
```

Conversely, `left == 0`, `left > 0`, or `left + 1` requires unboxing `left` and throws `NullPointerException`. Examine the types of both operands and the conversion context rather than looking only at the `==` syntax.

## 7. Primitive Patterns: actual status after Java 27

Java 23 introduced Primitive Types in Patterns, `instanceof`, and `switch` as a preview via JEP 455. The goal was to extend pattern matching to work with primitive types and conversions between primitive and reference types. The feature continued in preview across subsequent JDKs:

| JDK | JEP | Status in release |
|---|---|---|
| Java 23 | [JEP 455](https://openjdk.org/jeps/455) | 1st preview |
| Java 24 | [JEP 488](https://openjdk.org/jeps/488) | 2nd preview |
| Java 25 | [JEP 507](https://openjdk.org/jeps/507) | 3rd preview |
| Java 26 | [JEP 530](https://openjdk.org/jeps/530) | 4th preview |
| Java 27 | [JEP 532](https://openjdk.org/jeps/532) | 5th preview |

On 09/11/2026, the OpenJDK team announced stopping development of Primitive Types in Patterns, `instanceof`, and `switch`; draft JEP 8393282 planned as the 6th preview will be withdrawn and the feature will be removed from JDK 28, even with `--enable-preview`. Therefore:

- Do not treat primitive patterns as a stable Java feature.
- Do not include primitive pattern syntax from preview releases in new code that needs to upgrade through JDK 28.
- Do not assume `--enable-preview` in JDK 28 will keep this feature available.
- Use wrapper reference patterns, `case null`, null checks, and explicit numeric conversions as shown in the preceding sections.

JEP 455–532 remain valuable for understanding design history and legacy experimental code. They are not current implementation guidance. The withdrawal announcement also mentioned another design direction called Constant Patterns; this is separate design work, not a stable replacement API that applications can use right away.

## 8. Usage guidelines

- Use primitives when a value is always present and does not need to represent an absent state.
- Use wrappers when APIs, collections, or data models require a reference type or need to represent null intentionally.
- Check for null before any operation, condition, or call that could auto-unbox a wrapper.
- Use `Objects.requireNonNull` if null violates the contract; use a default value only when business logic clearly specifies the substitution.
- Use `Boolean.TRUE.equals(value)` when you only need to know the true state and want null treated as not true; check all three states if null has its own meaning.
- Use `OptionalInt`, `OptionalLong`, or `OptionalDouble` for potentially absent primitive results in return APIs.
- Use `instanceof Integer number` or a pattern switch on wrappers to check objects; remember this pattern does not convert arbitrary `Number` types to primitives.
- Use `Objects.equals` or `equals` to compare wrappers by value; do not use `==` between two wrappers for numeric comparison.
- Use `IntStream`, `LongStream`, `DoubleStream`, or primitive arrays in numerically intensive pipelines to avoid unnecessary boxing.
- Treat Primitive Types in Patterns as a preview withdrawn from the JDK 28 roadmap, not as a foundation for new code.

## Conclusion

Boxing and unboxing continue to be a stable part of Java, yet wrappers can be null and unboxing null always triggers `NullPointerException`. Stable pattern matching with wrappers helps check types and eliminate null cleanly; pattern switch also allows handling null via `case null`. Primitive Patterns was previewed from Java 23 to Java 27, but OpenJDK stopped development and scheduled its removal from JDK 28. For modern code, keep primitive/reference boundaries clear, handle null before unboxing, and use finalized reference patterns.

## References

- [Java Language Specification, Java SE 27 — §5.1.7 Boxing Conversion and §5.1.8 Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.1.7)
- [Java Language Specification, Java SE 27 — §15.20.2 The `instanceof` Operator](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.20.2)
- [Oracle Java 27 — Pattern Matching with `switch`, Null case Labels section](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html)
- [Oracle Java 27 — Type Patterns](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html)
- [JEP 394 — Pattern Matching for `instanceof` (Final)](https://openjdk.org/jeps/394)
- [JEP 441 — Pattern Matching for `switch` (Final)](https://openjdk.org/jeps/441)
- [JEP 455 — Primitive Types in Patterns, `instanceof`, and `switch` (Preview)](https://openjdk.org/jeps/455)
- [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488)
- [JEP 507 — Primitive Types in Patterns, `instanceof`, and `switch` (Third Preview)](https://openjdk.org/jeps/507)
- [JEP 530 — Primitive Types in Patterns, `instanceof`, and `switch` (Fourth Preview)](https://openjdk.org/jeps/530)
- [JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532)
- [OpenJDK Amber Spec Experts — Withdrawing the Primitive Patterns Preview Feature, 9 November 2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html)
- [OpenJDK / Inside Java — Withdrawing the Primitive Patterns Preview Feature, 11 November 2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [Java SE API — `OptionalInt`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalInt.html)
