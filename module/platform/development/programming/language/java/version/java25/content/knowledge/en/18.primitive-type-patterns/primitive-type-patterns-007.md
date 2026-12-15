# Enabling Preview and Weighing Stability Before Adopting Syntax in Shared Code



## 1. Conclusion Before Experimenting

**Primitive Types in Patterns, instanceof, and switch** is a Java 25 preview feature under **JEP 507 — Third Preview**. This feature extends pattern matching to use primitive types in pattern contexts, lets `instanceof` test conversions between primitive types, and extends `switch` to all primitive types.

The current status has changed since Java 25 was released:

- JDK 23: JEP 455, first preview.
- JDK 24: JEP 488, second preview.
- JDK 25: JEP 507, third preview.
- JDK 26: JEP 530, fourth preview; refined the concept of unconditionally exact conversion and `switch` dominance rules.
- JDK 27: JEP 532, fifth preview.
- On November 11, 2026, the Java language team announced **discontinuing development of this feature**. The planned sixth preview JEP was withdrawn; the feature will be removed from JDK 28 and cannot be re-enabled with `--enable-preview`.

Therefore, this lesson uses Java 25 to understand the syntax, conversion rules, and how to evaluate previews. You may experiment in a study project pinned to JDK 25, or read existing code that must be maintained on that exact runtime. **Do not introduce this feature into new libraries, APIs, or shared code**, because it did not become a permanent language feature and will no longer exist in JDK 28.

The withdrawal announcement also noted the design rationale: Project Valhalla is researching a new numeric model, including the possibility of user-defined numeric types. Locking down exact numeric conversion rules now could be premature while that numeric model continues to evolve.



## 2. What Problem Does This Feature Solve?

In traditional Java, pattern matching worked primarily with reference types. If a developer needed to test whether a primitive value could convert exactly to a smaller type, they typically had to write bounds checks and a cast manually.

For example, to safely convert `int` to `byte`, ordinary code must check limits:

```java
static Byte toByteIfInRange(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return null;
    }
    return (byte) value;
}
```

Primitive type patterns allow expressing the check and obtaining the converted value within the same pattern:

```java
static String classify(int value) {
    if (value instanceof byte small) {
        return "Value representable as byte: " + small;
    }
    return "Value outside byte range: " + value;
}
```

For `10`, pattern `byte small` matches. For `1000`, the pattern does not match because converting to `byte` would lose information.

The key point is that the pattern does not merely ask "can this be cast." It checks whether the conversion is **exact for the value being tested**. This helps avoid numeric casts that alter sign, magnitude, range, or precision.



## 3. Scope of Syntax Extended in JDK 25

JEP 507 spans several contexts:

| Context | Preview Capability |
|---|---|
| Type patterns | Use primitive types such as `byte`, `int`, `long`, `float`, `double`, `boolean`, `char` in patterns |
| `instanceof` | Test exact conversion between primitives, or from reference to primitive via permitted conversions |
| `switch` selector | Use any primitive type and corresponding wrapper as selector |
| `switch` patterns | Use primitive type patterns in `case` branches |
| Record patterns | Use primitive type patterns in record components |
| `when` guard | Combine patterns with additional conditions |

Two points must be distinguished:

- **Primitive type patterns** test whether a value can convert exactly to the target type and declare a pattern variable of that type.
- **Primitive selectors/constants in `switch`** expand the value types `switch` can accept, such as `long`, `float`, `double`, and `boolean`.

`when` is guard syntax that already existed in pattern matching. JEP 507 expands the types usable in patterns; the entire guard mechanism should not be viewed as a new feature exclusive to this JEP.


## 4. Core Rule: Testing Conversions Must Be Exact

A *testing conversion* may be valid at the type level yet still be inexact for a specific value. For example, Java can test a conversion from `int` to `byte`, yet not every `int` value lies within the `byte` range.

A testing conversion is considered **exact** if:

- It loses no numeric information.
- It causes no errors in conversion steps such as unboxing.
- The converted value preserves its numeric meaning under JLS rules.

Examples:

| Conversion | Source Value | Test Result | Reason |
|---|---:|---|---|
| `int` → `byte` | `10` | Matches | Value lies within byte range |
| `int` → `byte` | `1000` | Does not match | Normal cast yields `-24` |
| `int` → `float` | `16_777_216` | Can match | Value is represented exactly as float |
| `int` → `float` | `16_777_217` | Does not match | Float does not represent this value exactly |
| `double` → `int` | `42.0` | Matches | Conversion preserves value |
| `double` → `int` | `42.5` | Does not match | Fractional part would be lost |
| `double` → `int` | `NaN` | Does not match | Cannot convert to integer while preserving value |
| `double` → `int` | `-0.0` | Does not match | Converting to `0` loses negative sign of zero |

Code check example:

```java
static void checkExactConversions() {
    int exact = 16_777_216;
    int inexact = 16_777_217;

    System.out.println(exact instanceof float f1);   // true
    System.out.println(inexact instanceof float f2); // false

    double whole = 42.0;
    double fraction = 42.5;

    System.out.println(whole instanceof int i);      // true
    System.out.println(fraction instanceof int j);   // false
}
```

Do not arbitrarily replace this validation logic with casting and comparing back. JLS exactness rules handle floating-point cases, `NaN`, infinity, and negative zero by specific definition; round-trip casts can miss certain information-loss cases.



## 5. Using Primitive Type Patterns with the instanceof Operator

### 5.1. Checking Safe Narrowing Conversions

An `int` value can be tested for whether it is represented exactly as `byte`:

```java
static String toByteDescription(int value) {
    if (value instanceof byte small) {
        return "byte = " + small;
    }
    return "Cannot convert exactly to byte";
}
```

Variable `small` is initialized only when the pattern matches. If the conversion would lose information, the pattern returns `false` and the pattern variable is unused.

This style is useful when you need to validate a numeric range and extract the converted value simultaneously. However, because the feature was withdrawn from the roadmap, new production code should continue using explicit bounds checks or a stable conversion function.

### 5.2. Checking Wrapper Values and Unboxing

Primitive patterns can also test a reference value via permitted reference and unboxing conversions:

```java
static String fromObject(Object candidate) {
    if (candidate instanceof int value) {
        return "Integer value unboxable to int: " + value;
    }
    return "Does not match int";
}
```

With `candidate = Integer.valueOf(42)`, the pattern matches. With `null`, the pattern does not match; it does not unbox a null value and throw `NullPointerException`.

**The static type of the expression also matters.** A JLS example uses `List<Short>`:

```java
List<Short> values = List.of((short) 12);

if (values.get(0) instanceof int number) {
    System.out.println(number); // 12
}
```

Here the static type of `values.get(0)` is `Short`, so the check can unbox `short` and then widen to `int`. If that same value is held under static type `Object`, the checking rules differ because the compiler must evaluate valid testing conversions from `Object`.

Do not infer that any numeric wrapper can convert to any primitive target. The conversion must be valid statically and exact at runtime.

### 5.3. Checking a Primitive Type Without Declaring a Variable

The preview also extends the type comparison operator:

```java
int value = 1000;

if (value instanceof byte) {
    System.out.println("Can be represented exactly as byte");
} else {
    System.out.println("Cannot be represented exactly as byte");
}
```

The form with a pattern variable is usually more useful when you need the value after the check. The type comparison form fits when only a boolean answer is needed.



## 6. Extending switch to All Primitive Types

Previously, `switch` had restrictions on selector types. JEP 507 extends selectors to support all primitive types, including `long`, `float`, `double`, and `boolean`, along with their corresponding wrappers.

Example with `boolean`:

```java
static String describe(boolean enabled) {
    return switch (enabled) {
        case true -> "Enabled";
        case false -> "Disabled";
    };
}
```

Example with `long`:

```java
static String classify(long code) {
    return switch (code) {
        case 200L -> "Success";
        case 404L -> "Not found";
        case 500L -> "Server error";
        default -> "Other code";
    };
}
```

For `float` and `double`, case constants must follow the selector's type compatibility rules. For example:

```java
static String classifyTemperature(double value) {
    return switch (value) {
        case 0.0 -> "Freezing point";
        case 100.0 -> "Boiling point";
        default -> "Other temperature";
    };
}
```

These examples use a Java 25 preview language feature. Do not omit `--enable-preview` when compiling or running.



## 7. Combining Primitive Type Patterns in switch

Primitive type patterns let `switch` test a numeric value against different target types.

```java
static String classifyDouble(double value) {
    return switch (value) {
        case int intValue -> "Converted exactly to int: " + intValue;
        case double doubleValue -> "double value: " + doubleValue;
    };
}
```

Examples:

- `42.0` matches `int` because it converts exactly to `42`.
- `42.5` does not match `int`, so it proceeds to `double`.
- A value outside the `int` range also fails to match `int`.
- `NaN` still matches pattern `double`.

Pattern order matters. A wider pattern can dominate a narrower pattern. For instance, pattern `double d` must not appear before pattern `int i` in this switch, because `double` matches every value of a `double` selector; subsequent branches would be deemed unreachable.



## 8. Using Primitive Patterns Inside Record Patterns

JEP 507 allows primitive type patterns to appear in record component patterns.

```java
record Rgb(int red, int green, int blue) {}

static String describe(Rgb color) {
    return switch (color) {
        case null -> "No color";
        case Rgb(byte smallRed, byte smallGreen, byte smallBlue) ->
            "All three components are within byte range";
        case Rgb(int redValue, int greenValue, int blueValue) ->
            "Color has at least one component outside byte range";
    };
}
```

Branch `Rgb(byte ...)` matches only when all three components convert exactly to `byte`. Branch `Rgb(int ...)` handles the remaining records. `case null` is required because a record pattern does not match null.

In a switch with multiple record patterns, check dominance and exhaustiveness. Wider component patterns placed earlier can dominate narrower patterns placed later.



## 9. Combining when Guards with Primitive Patterns

Guards allow checking additional conditions after a pattern matches:

```java
static String describeNumber(double value) {
    return switch (value) {
        case double nanValue when Double.isNaN(nanValue) ->
            "Not a Number";
        case double infiniteValue when Double.isInfinite(infiniteValue) ->
            "Infinity";
        case double negativeValue when negativeValue < 0 ->
            "Negative";
        case double otherValue ->
            "Finite non-negative";
    };
}
```

The first branches use the same `double` primitive type pattern and then apply per-case guards. If the pattern does not match or the guard returns false, switch evaluation moves to the next label.

A guard must have type `boolean` or `Boolean`. If a guard uses an external variable, that variable must be `final` or effectively final per Java rules.



## 10. Understanding Dominance and Exhaustiveness Before Writing switch

Primitive patterns make dominance rules more intricate because one pattern can match a subset of another pattern's values via exact conversion.

Principles to remember:

- Pattern `double d` is unconditional for a `double` selector.
- Pattern `int i` on a `double` selector matches only values that convert exactly to `int`.
- Placing a wider pattern first can cause a narrower pattern below it to be dominated.
- Guards make a pattern non-unguarded; dominance rules treat guarded and unguarded labels differently.
- Switch expressions must be exhaustive.
- With reference-type selectors, handle `null` if the switch expression can receive null; primitive types have no null.

Ordering example:

```java
static String classify(double value) {
    return switch (value) {
        case int intValue -> "exact int";
        case double doubleValue -> "double";
    };
}
```

Reordering to put `case double` before `case int` causes the `int` branch to be dominated by the wider pattern. This is a compile-time error, not merely a branch that happens never to execute.

## 11. Enabling Preview in JDK 25

Primitive Types in Patterns is a **preview language feature**, so preview must be enabled at both compile time and runtime.

Check toolchain:

```bash
java -version
javac -version
```

Compile with JDK 25:

```bash
javac --release 25 --enable-preview -Xlint:preview -d out PrimitivePatternsDemo.java
```

Run with the same JDK 25:

```bash
java --enable-preview -cp out PrimitivePatternsDemo
```

Meaning:

| Option | Purpose |
|---|---|
| `--release 25` | Compile targeting Java SE 25 |
| `--enable-preview` | Allow the compiler to use JDK 25 preview language features |
| `-Xlint:preview` | Show warnings related to preview usage |
| `-d out` | Write class files into the `out` directory |

**Do not enable preview on only one side.** If compiled without `--enable-preview`, source using primitive patterns is rejected. If compiled with preview yet the runtime lacks `--enable-preview`, the JVM refuses to load preview-dependent class files.

`--enable-preview` applies to all preview features of the active release. There is no flag to enable only JEP 507.

In multi-module projects, modules containing preview sources must be compiled with the matching JDK and preview flag. Test runners or forked test processes must also receive the runtime flag. Do not distribute libraries containing preview class files to downstream consumers whose JDK/runtime you cannot control.



## 12. Preview Class Files Are Bound to the Exact JDK Release

A class file compiled from a preview language feature carries a marker indicating preview dependency for that release. Per the JVM Specification, such a class file can be loaded only when:

1. The runtime is the exact Java SE release the class file depends on.
2. Preview features for that release are enabled.

A Java 25 preview class file **cannot be loaded on JDK 26 or JDK 27**, even if those newer runtimes also enable `--enable-preview`. Preview features can change between releases, so bytecode is not treated as a cross-version compatible artifact.

This is a major risk when shipping preview code in libraries:

- Downstream users must run the exact JDK release.
- The runtime must enable preview.
- Upgrading the JDK requires recompiling and checking source code.
- A preview may change rules, become final, or be withdrawn in a later release.

Do not treat `--release 25` as a way to make a preview stable. It only locks the API/source target at Java 25; it does not remove the preview dependency from the class file.



## 13. Preview History and Latest Status

| JDK | JEP | Status |
|---|---|---|
| 23 | JEP 455 | First preview |
| 24 | JEP 488 | Second preview |
| 25 | JEP 507 | Third preview |
| 26 | JEP 530 | Fourth preview; updated exactness and dominance |
| 27 | JEP 532 | Fifth preview |
| 28 | — | Feature scheduled for removal; cannot be enabled with `--enable-preview` |

On November 11, 2026, the Java team announced stopping development of Primitive Types in Patterns, `instanceof`, and `switch`. The draft JEP for the sixth preview was withdrawn. The stated reason was that current exact numeric conversion rules need reconsideration in light of Project Valhalla developing a new direction for Java numerics, potentially including user-defined numeric types.

The Java language team intends to explore another feature called **Constant Patterns**, which may carry forward part of the work on primitive support in `switch`. That is an announced design direction, not a shipped feature or a drop-in compatible replacement for immediate use.

**Decision for new projects:** do not choose Primitive Types in Patterns as a syntactic foundation for shared code. Keep examples only in learning environments or projects pinned to JDK 25 to understand design history, inspect legacy code, and assess migration impact.



## 14. When Can You Experiment and When Should You Avoid It?

| Context | Decision | Reason |
|---|---|---|
| Lesson or isolated prototype on JDK 25 | Acceptable to try | Goal is understanding syntax and gathering experience |
| Reading or maintaining an app pinned to JDK 25 preview | Can keep temporarily in a controlled scope | Requires exact JDK 25 and runtime flag |
| Public library or shared dependency | Avoid | Preview class files lock downstream consumers to exact release |
| Service requiring regular JDK upgrades | Avoid | Source may fail to compile on the next release |
| New project targeting JDK 26/27 | Do not start with it | Feature development was halted even though these releases had previews |
| Project preparing to upgrade to JDK 28 | Must remove | JDK 28 is scheduled to drop the feature, even with preview enabled |

Previews are provided to gather real-world feedback. A feature appearing across multiple preview releases is not a commitment that it will become final. This feature was formally withdrawn from the roadmap by the Java team, so its risk level is higher than an active preview still under development.



## 15. Stable Alternatives for Shared Code

When safe `int` to `byte` conversion is needed, use an explicit range check:

```java
static Optional<Byte> toByte(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}
```

When checking wrapper types, use permanent reference patterns:

```java
static String describe(Object value) {
    if (value instanceof Integer number) {
        return "Integer: " + number;
    }
    if (value instanceof Long number) {
        return "Long: " + number;
    }
    return "Other type";
}
```

When classifying a floating-point number, write explicit conditions per business requirements:

```java
static String classifyStable(double value) {
    if (Double.isNaN(value)) {
        return "NaN";
    }
    if (Double.isInfinite(value)) {
        return "Infinity";
    }
    if (value < 0) {
        return "Negative";
    }
    return "Finite non-negative";
}
```

For `long`, `float`, `double`, or `boolean` selectors, if you want to avoid preview dependencies, use `if/else` or normalize values into an enum/reference type and handle them with a stable switch. Traditional switch constants for previously supported types remain usable; the preview extensions are the new selectors, constants, and patterns of JEP 507.

Stable alternatives may be more verbose than primitive patterns, yet they carry no preview dependency and compile/run across stable target JDKs.



## 16. Process for Evaluating a Codebase Using JEP 507

If an existing project has primitive patterns compiled with Java 25 preview, audit it before upgrading the JDK:

1. Locate `instanceof` expressions with primitive targets, e.g., `instanceof int`, `instanceof byte`.
2. Locate `switch` statements/expressions with `long`, `float`, `double`, `boolean` selectors or their wrappers.
3. Locate primitive type patterns in `case` labels.
4. Locate primitive patterns nested inside record patterns.
5. Note `when` guards and pattern orderings that could be affected by dominance.
6. Identify which modules/libraries publish preview-dependent class files.
7. Replace primitive patterns with range checks, reference patterns, and stable conversion logic.
8. Recompile on the target JDK without preview enabled.
9. Run unit tests for boundary values, precision-loss values, wrappers, null, NaN, and infinity.
10. Verify downstream artifacts contain no remaining preview-dependent class files.

In particular, do not merely change compiler flags or bump `--release` and expect old source code to keep compiling. JDK 28 is scheduled to remove the feature even when preview is enabled.



## 17. Lab: Controlled Experimentation on JDK 25

Create file `PrimitivePatternsDemo.java`:

```java
import java.util.Optional;

public class PrimitivePatternsDemo {

    record Point(int x, int y) {}

    static String narrow(int value) {
        if (value instanceof byte small) {
            return "byte=" + small;
        }
        return "int=" + value;
    }

    static String classify(double value) {
        return switch (value) {
            case int intValue -> "exact int=" + intValue;
            case double doubleValue -> "double=" + doubleValue;
        };
    }

    static String describe(Object candidate) {
        if (candidate instanceof int number) {
            return "Integer value=" + number;
        }
        return "not matched as int";
    }

    static String describePoint(Point point) {
        return switch (point) {
            case null -> "null";
            case Point(byte smallX, byte smallY) -> "small point";
            case Point(int xValue, int yValue) -> "general point";
        };
    }

    static Optional<Byte> stableAlternative(int value) {
        if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
            return Optional.empty();
        }
        return Optional.of((byte) value);
    }

    public static void main(String[] args) {
        System.out.println(narrow(10));
        System.out.println(narrow(1000));

        System.out.println(classify(42.0));
        System.out.println(classify(42.5));

        System.out.println(describe(Integer.valueOf(12)));
        System.out.println(describe(Short.valueOf((short) 12)));
        System.out.println(describe(null));

        System.out.println(describePoint(new Point(10, 20)));
        System.out.println(describePoint(new Point(1000, 20)));
        System.out.println(describePoint(null));

        System.out.println(stableAlternative(10));
        System.out.println(stableAlternative(1000));
    }
}
```

Compile and run on JDK 25:

```bash
javac --release 25 --enable-preview -Xlint:preview -d out PrimitivePatternsDemo.java
java --enable-preview -cp out PrimitivePatternsDemo
```

Observations:

- `narrow(10)` matches `byte`; `narrow(1000)` does not match.
- `classify(42.0)` matches `int`; `classify(42.5)` falls back to `double`.
- `Integer` can be tested against `int`; `Short` passed through an `Object` parameter does not automatically match `int`. The static type of the expression affects testing conversion.
- `Point(byte, byte)` matches only when both components convert exactly; remaining values match `Point(int, int)`.
- `stableAlternative` demonstrates an alternative that requires no preview.

This is a lab on a pinned Java 25 toolchain, not a recommendation to put preview features into production.



## 18. Checklist Before Enabling Preview

- [ ] Verified the exact JDK 25 and vendor/build supporting JEP 507.
- [ ] Understood that Primitive Types in Patterns is a third preview, not a final feature.
- [ ] Read the latest status: the Java team halted development and plans to remove the feature from JDK 28.
- [ ] Experimenting only in an isolated project, never introducing into new shared APIs/libraries.
- [ ] Used `javac --release 25 --enable-preview` to compile.
- [ ] Used `java --enable-preview` to run on the same JDK 25.
- [ ] Used `-Xlint:preview` to surface warnings clearly.
- [ ] Did not assume Java 25 preview class files can run on JDK 26/27.
- [ ] Tested exact conversions with boundary values and precision-loss cases.
- [ ] Tested wrappers, unboxing, null, `NaN`, infinity, and negative zero.
- [ ] Checked switch dominance and exhaustiveness.
- [ ] Have a stable replacement plan before upgrading the JDK.
- [ ] Did not treat `--enable-preview` as a way to restore the feature on JDK 28.

### Official References

1. [JEP 507 — Primitive Types in Patterns, instanceof, and switch (Third Preview)](https://openjdk.org/jeps/507)
2. [Oracle Java SE 25 — Primitive types in patterns, instanceof, and switch (Third Preview JLS)](https://docs.oracle.com/en/java/javase/25/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
3. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)
4. [Oracle Java SE 25 — JVM Specification, Preview Features](https://docs.oracle.com/javase/specs/jvms/se25/jvms25.pdf)
5. [JEP 12 — Preview Language and VM Features](https://openjdk.org/jeps/12)
6. [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview, JDK 26)](https://openjdk.org/jeps/530)
7. [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview, JDK 27)](https://openjdk.org/jeps/532)
8. [Inside.java — Withdrawing the Primitive Patterns Preview Feature (11 November 2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
9. [OpenJDK Amber Spec Experts — Withdrawing the Primitive Patterns preview feature](https://mail-archive.com/amber-spec-experts%40openjdk.org/msg00923.html)
