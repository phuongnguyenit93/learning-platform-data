# Dominance and unconditionally exact conversions

In pattern matching, a value should be bound to a pattern variable only when converting to the target type loses no information. Java 26 extends this rule to primitive type patterns, `instanceof`, and `switch`, while tightening **dominance** checks so the compiler catches `case` labels that can never be selected.

Two concepts are closely linked:

- **Exact testing conversion**: a testing conversion succeeds only if it loses no information and throws no exception.
- **Unconditionally exact conversion**: the compiler can prove beforehand that the conversion is always exact, or exact for a specific constant expression. This rule helps the compiler determine which pattern dominates another.

## 1. Feature status to know

Primitive Types in Patterns, `instanceof`, and `switch` remains a **preview language feature** in JDK 26 and JDK 27. History of preview rounds:

| JDK | JEP | Status |
| --- | --- | --- |
| 23 | JEP 455 | First preview |
| 24 | JEP 488 | Second preview |
| 25 | JEP 507 | Third preview |
| 26 | JEP 530 | Fourth preview; added unconditional exactness definitions and tightened dominance |
| 27 | JEP 532 | Fifth preview; JLS has no normative changes compared to the fourth preview |

Therefore, the primitive pattern syntax described here still requires enabling preview. Pattern matching features that were finalized earlier, such as pattern matching for `switch` with reference types, continue to work normally without preview flags. Do not infer that all of pattern matching is in preview simply because primitive patterns are not yet final.

## 2. What is an exact testing conversion?

In the testing context of `instanceof` or a `case` pattern, Java may attempt to convert a value from its source type to the type declared by the pattern. The test is considered a match only when the conversion is **exact**: the result preserves information and raises no exception. If the conversion loses information, the pattern does not match; Java does not silently take a truncated value to initialize the pattern variable.

Example with `int` and `byte`:

```java
static void printByteIfExact(int value) {
    if (value instanceof byte b) {
        System.out.println("Byte value: " + b);
    } else {
        System.out.println("Cannot represent this int exactly as byte");
    }
}
```

With `value = 10`, converting `int` to `byte` preserves the value, so the pattern matches and `b` receives `10`. With `value = 1000`, a regular cast `(byte) 1000` yields `-24`, altering the value; thus the pattern `byte b` does not match and the `else` branch runs.

This differs from regular primitive casting:

```java
int value = 1000;
byte truncated = (byte) value; // -24: loses information but still executes
```

Pattern matching uses a safe test. When the conversion is not exact, it simply returns a non-match result; it does not place an erroneous value into the pattern variable.

Exactness can be affected by multiple forms of information loss:

- **Magnitude**: the magnitude of the value changes, e.g., `1000` becoming `-24` when casting `int` to `byte`.
- **Precision**: significant bits are lost, e.g., a large `int` converted to `float`.
- **Range**: the value exceeds the representable range of the target type.
- **Sign**: sign is lost, e.g., `-0.0f` converted to an integral type becoming `0`.

With `float` to `int`, `100.0f` can convert exactly to `100`; `100.25f` is inexact because integer conversion drops the fractional part. `NaN`, both infinities, and `-0.0f` also do not convert exactly to integral types: the result may lose special-value information or the negative sign, respectively. If the test is inexact, the primitive pattern does not match.

## 3. Two kinds of unconditionally exact conversions

Most testing conversions can only be determined as exact or inexact once an actual value is available at runtime. However, there are cases where the compiler can prove exactness at compile time. The JLS calls these *unconditionally exact testing conversions* and divides them into two kinds.

### Type-based unconditionally exact

These are conversions that are always exact based solely on the source and target types, regardless of the specific value. According to the JLS, these cases include:

- Identity conversion: the source and target types are the same.
- Exact widening primitive conversion: primitive widening that always preserves the value.
- Widening reference conversion: converting from a subtype reference to an appropriate supertype/interface.
- Boxing conversion: converting a primitive to its corresponding wrapper.
- Boxing conversion followed by a widening reference conversion: e.g., `int` to `Integer`, then `Integer` to `Number`.

Some examples of primitive conversions that are always exact:

| Source type | Target type | Always exact? | Reason |
| --- | --- | --- | --- |
| `byte` | `int` | Yes | Every byte value can be represented as an int |
| `short` | `long` | Yes | Expands representation range without losing values |
| `int` | `double` | Yes | double has sufficient precision to represent every int value |
| `float` | `double` | Yes | Every float value is represented exactly as a double |
| `int` | `float` | No | Some large ints lose precision bits when converted to float |
| `long` | `double` | No | Some longs cannot be represented exactly as double |

Note: *widening* is not synonymous with *exact*. Exact widening primitive conversions include conversions between integral types, `byte`/`short`/`char` to floating-point types, `int` to `double`, and `float` to `double`. `int` to `float` and `long` to `double` are both widening primitive conversions yet can lose precision; they are not type-based unconditionally exact.

### Value-based unconditionally exact

Some conversions can lose information for many values of the same type, yet are exact for a specific constant expression. The compiler can evaluate that value beforehand and prove the conversion loses no information. This is a *value-based unconditionally exact conversion*.

This kind applies only when the source value is a constant expression and the testing conversion of that specific value is exact. The conversion groups that can appear include:

- Narrowing primitive conversion.
- Widening-and-narrowing primitive conversion.
- Widening primitive conversion that is not inherently exact for all values of the source type.

Example:

```java
// int -> byte is narrowing, but literal 42 is within the byte range.
// The compiler proves this conversion is exact.
```

The `int` literal `42` can convert to `byte` without changing its value. Similarly, the `int` literal `16_777_216` can convert to `float` exactly. Conversely, `16_777_217` cannot be represented exactly as a `float`; it is rounded to an adjacent float value.

A variable that merely happens to hold `42` does not automatically become a constant expression. For example, `int value = 42;` is a mutable variable; the compiler cannot rely on its current value to conclude a conversion is always exact. A constant variable such as `static final int LIMIT = 42;` initialized with a constant expression can be used as a compile-time constant.

## 4. Dominance in switch

A `case` is **dominated** if every value that can match that label already matches a preceding `case` label. The compiler reports a compile-time error because the later label can never be selected.

For patterns, a pattern `p` dominates a pattern `q` when every value matching `q` also matches `p`. This rule is based on exact convertibility between types, not on testing a few runtime values.

Example with reference types:

```java
static String describe(Object value) {
    return switch (value) {
        case Object object -> "An object";
        case String text -> "A string"; // Compile-time error: dominated
    };
}
```

Every `String` is an `Object`, so the preceding `case Object object` already receives all values that `case String text` could receive. Place specific patterns before general patterns:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "A string";
        case Object object -> "An object";
    };
}
```

The same rule applies to primitive patterns, except the compiler must account for the exactness of primitive conversions.

## 5. Type-based exactness determines dominance between primitive patterns

Consider a switch with a `float` selector:

```java
static String classify(float value) {
    return switch (value) {
        case int i -> "int: " + i;
        case byte b -> "byte: " + b; // Compile-time error: dominated
        default -> "not exactly representable as int";
    };
}
```

The compiler reports an error on `case byte b`. The reason is not that every `float` converts to `int` or `byte`. Both patterns match only values that can be converted exactly. However, every `float` value that can convert exactly to `byte` also converts exactly to `int`, because `byte` to `int` is an exact widening primitive conversion.

Thus, any value that could match `case byte b` has already matched the preceding `case int i`. `case int i` dominates `case byte b`.

Reorder so that the narrower pattern is tested first:

```java
static String classify(float value) {
    return switch (value) {
        case byte b -> "byte: " + b;
        case int i -> "int: " + i;
        default -> "not exactly representable as int";
    };
}
```

For example, `100.0f` matches `byte` first; `1000.0f` cannot be represented as byte but can convert exactly to int so it matches the int branch; `100.25f` does not convert exactly to int so it enters `default`.

This also explains why `case int i` is unconditional when the selector has type `int`: the identity conversion is always exact, so the pattern matches every selector value. An unconditional pattern acts like `default` and dominates any patterns or `default` placed after it:

```java
static String invalid(int value) {
    return switch (value) {
        case int i -> "int";
        case float f -> "float"; // Compile-time error: int pattern is unconditional
    };
}
```

Conversely, `case float f` is not unconditional for an `int` selector, because converting `int` to `float` can lose precision. It matches only those int values that can be represented exactly as float.

## 6. Value-based exactness determines dominance with case constants

A preceding pattern can also dominate a `case` constant if the compiler proves that constant converts to the pattern type exactly.

Narrowing example from `int` to `byte`:

```java
static String invalid(int value) {
    return switch (value) {
        case byte b -> "byte: " + b;
        case 42 -> "the number 42"; // Compile-time error: dominated
        default -> "outside byte range";
    };
}
```

`case byte b` matches only int values within the byte range. The literal `42` definitely falls within that range, so converting constant `42` from int to byte is value-based unconditionally exact. Consequently, the `case 42` branch can never be selected.

Widening example from `int` to `float`:

```java
static String invalid(int value) {
    return switch (value) {
        case float f -> "exact float: " + f;
        case 16_777_216 -> "integer constant"; // Compile-time error: dominated
        default -> "not exactly representable as float";
    };
}
```

`16_777_216` can be represented exactly as `float`, so it already matches the `float f` pattern. This is value-based unconditionally exact: the `int` type in general does not always convert to `float` exactly, but the compiler knows this specific literal converts exactly.

The value `16_777_217` is different: it cannot be represented exactly as float. Thus the `float f` pattern does not accept that value; the compiler does not treat a constant label containing this value as dominated by the float pattern. Do not generalize that all integers larger than `16_777_216` are unrepresentable as float; some larger values are still represented exactly, just not every consecutive integer.

## 7. Guards and case label ordering

Dominance considers only unguarded pattern labels, or labels whose guard is the constant expression `true`. A normal guard can evaluate to `false`, so the compiler does not treat it as covering the entire pattern.

Valid example:

```java
static String classify(int value) {
    return switch (value) {
        case int i when i > 0 -> "positive";
        case 1 -> "one";
        case int i -> "other integer";
    };
}
```

The guard `i > 0` is not treated as unconditional; the compiler does not conclude that it dominates `case 1`. However, when an unguarded `case int i` appears, that pattern is unconditional for an int selector and must be the last label that can receive int values.

If the guard is the constant expression `true`, the label is treated as unguarded:

```java
switch (value) {
    case int i when true -> "all integers";
    case int i -> "unreachable"; // Compile-time error: dominated
}
```

> A readable ordering in many guarded switches is: specific constant cases, guarded patterns, then broad unguarded patterns. Even so, verify dominance using actual types and exactness rather than applying this ordering as a substitute for the JLS rules.

## 8. How to enable preview to test on JDK 26 and 27

Primitive Types in Patterns, `instanceof`, and `switch` is not yet a permanent feature. You must use the same JDK version at compile time and runtime, and enable preview in both steps.

With JDK 26:

```bash
javac --enable-preview --release 26 -d out src/PrimitivePatternDemo.java
java --enable-preview -cp out PrimitivePatternDemo
```

With JDK 27:

```bash
javac --enable-preview --release 27 -d out src/PrimitivePatternDemo.java
java --enable-preview -cp out PrimitivePatternDemo
```

Do not compile preview code with JDK 26 and then run that class file on JDK 27. Preview class files are tied to the release that generated them; moving to another JDK requires reading the JEP/JLS of the target release and recompiling with that exact JDK.

## 9. Procedure for analyzing dominance errors

When the compiler reports `this case label is dominated by a preceding case label`, inspect in sequence:

1. Identify the selector type of the `switch` and the type declared by each pattern.
2. Determine for which values the testing conversion from the selector to each pattern can be exact.
3. For two patterns, check whether every value that can match the later pattern always matches the preceding pattern.
4. For a constant case, check whether a preceding pattern is unconditional for the constant's type or has a value-based unconditionally exact conversion for that specific constant.
5. Check guards: guards other than constant `true` generally do not establish dominance because they can fail.
6. Move the more specific label earlier, or adjust the broad pattern making the later label unreachable.

If the compiler reports a conversion error or an inapplicable pattern, that is a different issue from dominance: first verify that a testing conversion is permitted between the source type and the pattern type. A conversion may exist yet still be inexact for runtime values.

## 10. Applying in production code

Primitive patterns in JDK 26 and 27 remain in preview. If a project requires a stable language, do not enable preview merely to use new syntax in public libraries or APIs. You can use explicit range checks before casting:

```java
static Byte toByteIfInRange(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return null;
    }
    return (byte) value;
}
```

This is the current standard approach with no preview dependency. When the feature is finalized in a future JDK, re-check the JEP and language documentation of that version before replacing verified logic.

## Key takeaways

- A testing conversion matches only when it loses no information and throws no exception; an inexact conversion causes the pattern not to match.
- Type-based unconditionally exactness is proven from source/target types; value-based unconditionally exactness is proven for a specific constant expression.
- Widening is not always exact: `int` to `float` and `long` to `double` can lose precision.
- A preceding unguarded pattern dominates a later pattern if every value matching the later pattern also matches the preceding pattern.
- Unconditional patterns act like `default`; constants can be dominated by a preceding pattern if the constant's conversion is exact.
- Guards other than constant `true` are generally not used to determine dominance.
- Primitive Types in Patterns remains preview in JDK 26 (JEP 530) and JDK 27 (JEP 532); `--enable-preview` is required at both compile and run time.

## References

- [Java Language Changes by Release, Java SE 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html) — JEP 530 changes in JDK 26.
- [Pattern Matching with switch, Java SE 26](https://docs.oracle.com/en/java/javase/26/language/pattern-matching-switch.html) — dominance and unconditionally exact conversions, with compile-time error examples.
- [Safe Casting with instanceof and switch, Java SE 26](https://docs.oracle.com/en/java/javase/26/language/safe-casting-instanceof-switch.html) — exact testing conversions between primitive types.
- [JLS Preview Specification, Java SE 26: Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/javase/specs/jls/se26/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — sections 5.7.1, 5.7.2, 14.11.1, and 14.30.3.
- [Java Language Changes by Release, Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — JEP 532, fifth preview.
- [JLS Preview Specification, Java SE 27: Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — confirms the fifth preview has no normative changes.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530) and [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — feature goals and lifecycle.
