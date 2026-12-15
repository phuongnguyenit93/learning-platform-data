# Primitive patterns in record patterns

Record patterns let you test whether a value belongs to a record and extract the record's components directly inside the pattern matching expression. Since Java 21, record patterns have been a permanent feature. Java 26 extends this capability with **primitive type patterns** in the component list, allowing a component of a primitive type to be tested and safely converted to another primitive type.

However, primitive patterns are not a stable feature of Java 26. They are in their fourth preview via JEP 530. JDK 27 continues the fifth preview, yet on 2026-11-09 the Project Amber development team announced stopping development and decided to remove the feature from JDK 28. Therefore, this content is useful for understanding and reading experimental code on JDK 26/27; primitive patterns should not be chosen as a foundation for production code that needs to upgrade across future JDK releases.

## 1. Record patterns and component patterns

A record pattern has the record name and a list of patterns corresponding to the declared components. When matching, Java checks the record type, invokes each component's accessor, and proceeds to test the corresponding pattern.

```java
record Point(double x, double y) {}

static void printPoint(Object value) {
    if (value instanceof Point(var x, var y)) {
        System.out.println("x = " + x + ", y = " + y);
    }
}
```

`Point(var x, var y)` both checks that `value` is a `Point` and extracts the two component values into pattern variables `x` and `y`. `var` infers the `double` type from the components. There is no need to manually call `point.x()` and `point.y()` after matching.

Basic record patterns have been a permanent feature since Java 21 (JEP 440), and `var` can extract primitive components without preview. Explicit syntax like `Point(double x, double y)` uses primitive type patterns, so it still requires preview in JDK 26. Primitive patterns extend this style: the declared type of the pattern variable can differ from the component type, provided the value conversion at runtime is exact.

## 2. Matching a primitive component with another primitive type

Typical example from Java 26 documentation:

```java
public class PrimitiveRecordPatternDemo {
    record Cup(double d) {}

    static void inspect(Object value) {
        if (value instanceof Cup(double d)) {
            System.out.println("Cup contains double: " + d);
        }
        if (value instanceof Cup(float f)) {
            System.out.println("Cup contains float: " + f);
        }
        if (value instanceof Cup(int i)) {
            System.out.println("Cup contains int: " + i);
        }
    }

    public static void main(String[] args) {
        Cup cup = new Cup(34.567f);
        inspect(cup);
    }
}
```

Output is similar to:

```text
Cup contains double: 34.56700134277344
Cup contains float: 34.567
```

There is no `Cup contains int` line. Reason:

- `Cup(double d)` matches because the component has type `double`.
- `Cup(float f)` matches because the `double` value inside the record is the original `float` value widened to `double`; converting back to `float` loses no information.
- `Cup(int i)` does not match because the value has a fractional part. Converting to `int` would lose this information.

The number `34.56700134277344` is the exact `double` representation of the approximate value stored as a `float` when passing `34.567f` to the constructor. The pattern `float f` recovers the exact original `float` value. If constructed with `new Cup(34.567)` (a `double` literal), the pattern `Cup(float f)` does not match because converting that value to `float` would lose precision.

## 3. Exact conversion rule

A primitive pattern does not perform a potentially lossy cast and still consider it a match. Java considers a component matched only when the *testing conversion* to the type in the pattern is **exact**: the conversion loses no information and throws no exception.

Exactness is evaluated based on the actual value, not solely on the type pair. Some cases:

| Component type | Primitive pattern | When can it match? |
|---|---|---|
| `double` | `double d` | Always matches a valid component of type `double` |
| `double` | `float f` | Only when converting from the `double` value to `float` loses no information |
| `double` | `int i` | Only when the value is an integer within the `int` range and conversion loses no information |
| `int` | `long n` | Can match because widening `int` to `long` is exact |
| `int` | `byte b` | Only when the component value is within the `byte` range |

Example with a narrowing conversion:

```java
record Reading(int value) {}

static void inspectReading(Reading reading) {
    if (reading instanceof Reading(byte value)) {
        System.out.println("Can represent exactly as byte: " + value);
    } else {
        System.out.println("Value cannot be represented exactly as byte");
    }
}
```

`new Reading(100)` can match `Reading(byte value)`, while `new Reading(200)` cannot because 200 is outside the `byte` range. The pattern does not silently truncate bits like a cast `(byte) 200`.

For floating-point numbers, a conversion can lose precision or representation range. For instance, `double` to `float` can round, overflow to infinity, or turn a non-zero value into 0. Such cases are not considered a match if the conversion is not exact. For integers, narrowing conversions can alter magnitude or sign; the pattern matches only if the specific value is preserved.

This rule should not be understood as Java allowing only widening conversions. A narrowing conversion can still match if the specific value lies within the target range and loses no information. Conversely, even some widening conversions can lose precision, such as `int` to `float` for sufficiently large integers.

## 4. `var` differs from a primitive type pattern

In a record pattern, `var` tells the compiler to infer the component's type. It does not check whether the value can be represented exactly as another primitive type.

```java
record Cup(double d) {}

static void printCup(Object value) {
    if (value instanceof Cup(var amount)) {
        // amount has type double because component d has type double.
        System.out.println(amount);
    }
}
```

Comparison:

- `Cup(var amount)` infers `amount` as `double`, following the declared type of the component.
- `Cup(float amount)` requires the `double` component to convert exactly to `float`; otherwise, the entire record pattern fails to match.

Use `var` when you simply need to extract the component value with its natural type. Use a primitive type pattern when the actual goal is to test exact representability as another primitive type.

## 5. Combining with nested record patterns

Primitive patterns can sit deep inside nested record patterns. This helps check both data structure and numeric representation conditions in the same expression.

```java
record Coordinate(double latitude, double longitude) {}
record SensorReading(String sensorId, Coordinate location, double value) {}

static void inspect(Object input) {
    if (input instanceof SensorReading(
            String id,
            Coordinate(double latitude, double longitude),
            float value)) {
        System.out.printf(
                "%s: (%f, %f), reading as float = %f%n",
                id, latitude, longitude, value);
    }
}
```

The pattern matches only when:

1. `input` is a `SensorReading`.
2. Component `sensorId` matches `String id`.
3. Component `location` matches record `Coordinate`, and then the two coordinate components match `double`.
4. Component `value` can convert exactly from `double` to `float`.

A `null` value does not match an outer record pattern. If a reference component uses a nested record pattern or a type pattern requiring a specific object, a `null` component also fails that pattern. Record accessors are invoked during deconstruction; if an accessor completes abruptly, pattern matching may throw `MatchException` with the corresponding cause.

## 6. Using in `switch` and pattern ordering

Record patterns are part of pattern matching in `switch`. When primitive patterns are enabled in preview, component patterns can also test primitive conversions in each branch.

```java
record Cup(double d) {}

static String describe(Cup cup) {
    return switch (cup) {
        case Cup(float f) when f > 0 ->
                "Value represented exactly as float and positive: " + f;
        case Cup(double d) ->
                "Retains double value: " + d;
    };
}
```

The branch `Cup(float f)` matches only the subset of `double` values that convert exactly to `float` and satisfy `f > 0`. The branch `Cup(double d)` handles the remaining values. A pattern covering all values of the `double` component must be placed after narrower patterns; if a covering pattern appears earlier, subsequent patterns may fail dominance checks and produce a compile error.

JDK 26 (JEP 530) adjusts the definition of *unconditional exactness* and tightens dominance checks in `switch`. Therefore, when moving experimental code from JDK 25 to JDK 26, recompile rather than assuming every old `case` order remains accepted.

## 7. Preview status and feature withdrawal decision

The status of two parts must be distinguished:

- **Basic record patterns:** permanent since Java 21, no `--enable-preview` needed.
- **Primitive type patterns inside record patterns:** preview in JDK 26 per JEP 530 (fourth); continues preview in JDK 27 per JEP 532 (fifth). This is not yet stable Java SE syntax.

If you only want to experiment with the syntax on JDK 26, enable preview when compiling and running using the exact JDK 26:

```bash
javac --release 26 --enable-preview -d out src/PrimitiveRecordPatternDemo.java
java --enable-preview -cp out PrimitiveRecordPatternDemo
```

With JDK 27, use JDK 27 in both steps and change the release level to 27:

```bash
javac --release 27 --enable-preview -d out src/PrimitiveRecordPatternDemo.java
java --enable-preview -cp out PrimitiveRecordPatternDemo
```

Preview features are tied to their corresponding release. Do not compile with one JDK's preview and expect to run that class as a permanent feature on another JDK. Recompile and re-test source code on every JDK upgrade.

**Important update as of 2026-11-27:** an announcement on the `amber-spec-experts` mailing list on 2026-11-09 stated that the development team decided to stop developing Primitive Types in Patterns, `instanceof`, and `switch`; the draft JEP for the sixth preview will be withdrawn and the feature will be removed from JDK 28. The reason is that the current design relies on exact numeric conversion rules, while Project Valhalla is still evolving new directions for numeric types, potentially including user-defined numeric types. Standardizing conversion rules at this point could be premature.

The announcement also mentions a Constant Patterns design direction being prepared to support certain uses of constants in `switch` and nested inside record patterns, such as `case Point(0, 0)`. This is a different development direction and does not mean primitive type patterns have become a stable feature or can directly substitute for all use cases.

## 8. Long-term compatible alternative

For production code that needs to run on future JDKs, use already-stable basic record patterns to extract components, then perform conversions and condition checks explicitly. The following example accepts only finite values that can be represented exactly as `float`:

```java
record Cup(double d) {}

static void inspectStable(Object value) {
    if (value instanceof Cup cup) {
        double d = cup.d();
        float f = (float) d;

        if (Double.isFinite(d) && (double) f == d) {
            System.out.println("Exact float value: " + f);
        } else {
            System.out.println("Keep the double value: " + d);
        }
    }
}
```

If you need to convert `double` to `int`, check finiteness, value range, and fractional part before casting:

```java
static boolean fitsExactlyInInt(double value) {
    return Double.isFinite(value)
            && value >= Integer.MIN_VALUE
            && value <= Integer.MAX_VALUE
            && value == Math.rint(value);
}
```

The specific check must fit the application's data domain. The example above deliberately excludes NaN and infinity because it only accepts finite numbers; if business rules differ, define those rules explicitly. Do not replace an exactness check with a plain narrowing cast.

## 9. Key takeaways

- Basic record patterns have been a permanent feature since Java 21; primitive type patterns inside component lists remain preview in JDK 26 and JDK 27.
- A primitive pattern can request converting a component to another primitive type, but matches only if the conversion at runtime is exact.
- Narrowing conversions are not automatically forbidden; they match specific values if no information is lost.
- `var` infers the component type and does not test representability in another primitive type.
- `null` does not match a record pattern; nested patterns must also satisfy each component's conditions.
- Per the 2026-11-09 announcement, Primitive Patterns will be removed from JDK 28. Do not use this preview syntax as a foundation for code requiring long-term maintenance.
- For production code, use stable record patterns to extract components and validate ranges/precision with explicit logic.

## References

- [Java SE 26 Language Guide: Record Patterns](https://docs.oracle.com/en/java/javase/26/language/record-patterns.html)
- [Java SE 26 JLS: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://docs.oracle.com/en/java/javase/26/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Java Language Changes by Release — Java SE 26](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html)
- [JEP 530: Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530)
- [JDK 27 Release Notes — Primitive Types in Patterns (Fifth Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532)
- [OpenJDK Amber Spec Experts: Withdrawing the Primitive Patterns preview feature, 09/11/2026](https://www.mail-archive.com/amber-spec-experts%40openjdk.org/msg00923.html)
- [JEP 440: Record Patterns](https://openjdk.org/jeps/440)
- [JEP 12: Preview Features](https://openjdk.org/jeps/12)
