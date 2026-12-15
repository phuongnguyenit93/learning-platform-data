# Impact of boxing, unboxing, and `null` in pattern matching

## 1. Context: Java 24 extends pattern matching to primitive types

In Java, primitive types such as `int`, `long`, `double`, and `boolean` store values directly, whereas *wrapper* types such as `Integer`, `Long`, `Double`, and `Boolean` are **reference types** and can hold `null`. Two familiar conversions are:

- **Boxing:** `int` → `Integer`, `double` → `Double`, etc.
- **Unboxing:** `Integer` → `int`, `Double` → `double`, etc.

Before primitive patterns were introduced, many programs had to check the wrapper type and then manually unbox or cast. **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** in **Java 24** extends *testing contexts* so primitive type patterns can participate in `instanceof`, `switch`, and record patterns. Matching evaluates **both types and conversion exactness**, not merely class names.

In the **Primitive Patterns** chapter of module `JAVA_VERSION_JAVA24`, understanding boxing, unboxing, and `null` is especially helpful when handling optional values, receiving `Object` or wrappers from APIs, and validating values before narrowing to smaller types. This is a capability distinct from finalized APIs in Java 24 such as Stream Gatherers and the Class-File API.

> **Status as of November 2026:** Primitive types in patterns **remain in preview**, not a standard Java feature: Java 24 uses **JEP 488 (2nd preview)**, Java 25 uses **JEP 507 (3rd)**, Java 26 uses **JEP 530 (4th)**, and Java 27 uses **JEP 532 (5th)**. Java 26 refined *unconditional exactness* and *dominance* rules; Java 27 continues the preview with Java 26's design. Therefore, do not assume enabling preview on one JDK allows reusing preview bytecode verbatim from another JDK version. For long-term maintainable software, prefer a supported JDK (such as Java 25 LTS) and keep preview dependencies replaceable.

## 2. Distinguishing boxing, unboxing, and testing conversions

| Concept | Example | Consequence |
| --- | --- | --- |
| Boxing | `Integer boxed = 42;` | Creates or reuses an `Integer` wrapper from an `int`; a wrapper is an object and can be assigned to reference variables. |
| Unboxing | `int raw = boxed;` | Extracts `int` from `Integer`; if `boxed == null`, throws `NullPointerException`. |
| Reference type pattern | `obj instanceof Integer i` | Checks whether the reference value matches `Integer`; `null` **does not match** in `instanceof`. |
| Primitive type pattern | `boxed instanceof int i` | Attempts to unbox and bind an `int` variable **only when the test matches**; for `null`, the test returns `false`. |
| Testing conversion | `large instanceof byte b` | Can test narrowing conversions; matches only when conversion is **exact** (no information loss). |

**Core difference:** `(byte) 300` is an ordinary cast that can overflow. `300 instanceof byte b` is a test and **does not match** because no `byte` value is exactly equivalent to 300.

Java 24 JLS section **5.7 – Testing Contexts** permits more conversions than ordinary assignment: widening/narrowing primitive, boxing, boxing followed by reference widening; from a reference, widening/narrowing reference and unboxing, sometimes followed by primitive widening. However, **not every arbitrary chain of conversions is valid**.

### Two layers of checking

1. **Compile time:** Is there a valid *testing conversion* between the source expression's static type and the target type? If not, the compiler reports an error; the pattern cannot run.
2. **Runtime:** For the concrete value, is the conversion **exact**? If it does not match, the pattern evaluates to `false` and the pattern variable is not bound. In a testing context, failed unboxing due to `null` does not produce a primitive value.

*Exactness* is determined by the specification's rules, including the sign of zero, `NaN`, or floating-point precision loss. Do not try to simulate the full JLS algorithm using a naive round-trip cast comparison.

## 3. Boxing in `instanceof`: from primitive to wrapper

With **JDK 24 with preview enabled**, you can write:

```java
int count = 42;

if (count instanceof Integer boxed) {
    System.out.println(boxed.getClass().getSimpleName()); // Integer
    System.out.println(boxed.intValue());                  // 42
}

short small = 7;
if (small instanceof Number number) {
    System.out.println(number); // 7
}
```

- `count` has type `int`. Pattern `Integer boxed` uses **boxing `int` → `Integer`**, then binds a reference-type variable. This conversion is value-exact.
- `small` has type `short`. Pattern `Number number` allows **boxing `short` → `Short`**, followed by reference widening `Short` → `Number`. There is no conversion to `Integer` along the way.
- When you only need to inspect or manipulate primitive numbers, prefer keeping primitive types; boxing is only needed when an API or pattern requires a reference type. Avoid assuming every boxing operation allocates a new object, as the runtime may reuse or optimize wrappers.

**No automatic "cross-wrapper boxing"**:

```java
int n = 42;

// COMPILE ERROR: int does not box to Long.
// boolean wrong = n instanceof Long;

// Right if you want to check whether the int value converts exactly to long:
boolean exact = n instanceof long;
System.out.println(exact); // true
```

Nor does `Integer` automatically turn into `Long` just because both extend `Number`. If business logic requires numeric type conversion, clearly separate primitive value checks from wrapper class checks.

## 4. Unboxing in `instanceof`: from wrapper to primitive

`Integer` does not contain "a nullable primitive"; it is a **reference to a wrapper**, whereas type `int` always holds a value.

```java
Integer present = Integer.valueOf(42);
Integer absent = null;

if (present instanceof int value) {
    System.out.println(value + 1); // 43; value has type int
}

System.out.println(absent instanceof int value); // false
System.out.println(absent instanceof Integer value); // false
```

For non-null values, `present instanceof int value` performs an `Integer` → `int` testing conversion (unboxing), binding `value` when the conversion is exact. For `absent`:

- `absent instanceof int value` returns **`false`**; it does not invoke unboxing like an ordinary assignment that must succeed.
- `absent instanceof Integer value` also returns **`false`**, because a **top-level type pattern** in `instanceof` does not match `null`.
- There is no "`int` equal to `null`" when a match fails, and `value` cannot be used outside the scope where the compiler proves matching succeeded.

Contrast with **direct unboxing**:

```java
Integer absent = null;

// Throws NullPointerException:
// int value = absent;

// Safer: explicit null check.
int value = absent != null ? absent.intValue() : 0;
System.out.println(value); // 0
```

In the last snippet, `0` is an **application-policy default**, not a result supplied automatically by a primitive pattern. If `null` means "data not entered yet", do not silently replace it with 0 when the two states must be distinguished.

### Converting from wrapper to wider primitive

```java
Integer original = 1_000;

if (original instanceof long widened) {
    System.out.println(widened); // 1000
}
```

From `Integer`, the test performs unboxing to `int` followed by primitive widening to `long`: for non-null values, it preserves the value. Conversely, do not assume every wrapper can be unboxed and arbitrarily narrowed simply by changing the primitive name in the pattern; **convertibility also depends on the source's static type** and the valid conversion chains in JLS section 5.7.

## 5. Matching `Object` or `Number` holding a wrapper

Generic APIs often return `Object` or `Number`. Primitive patterns can check the actual wrapper type via testing conversions instead of blind casting:

```java
Object rawValue = Integer.valueOf(123);

if (rawValue instanceof int n) {
    System.out.println("Integer value: " + n); // 123
}

Object missing = null;
System.out.println(missing instanceof int n); // false
```

When `rawValue` has static type `Object`, the `int` pattern can use a **checked narrowing reference conversion** to the matching wrapper followed by unboxing. For a matching `Integer` object, the test matches; if the runtime type does not match, the test fails instead of requiring a direct `(Integer) rawValue` cast and unbox.

Application example:

```java
static String parseStatus(Object input) {
    if (input == null) {
        return "no data";
    }
    if (input instanceof int status) {
        return status == 200 ? "OK" : "HTTP " + status;
    }
    return "not an Integer status code";
}
```

If you need to accept `Short`, `Long`, `BigInteger`, and other numeric representations as well, specify the conversion policy explicitly. Do not assume every `Number` is an `Integer` or call `intValue()` without assessing precision loss.

## 6. `null` in `switch`: different from `instanceof`

In **Java 24** with primitive patterns preview, `switch` can use primitive or reference selectors, and `case` labels can use primitive patterns and guards. When the selector is a nullable reference type, **handle `case null` separately**.

```java
static String describe(Object input) {
    return switch (input) {
        case null     -> "no value";
        case int n    -> "unboxed Integer: " + n;
        case String s -> "string: " + s;
        default       -> "other type";
    };
}
```

Expected output:

| Input | Selected branch |
| --- | --- |
| `describe(null)` | `case null` |
| `describe(Integer.valueOf(42))` | `case int n`, variable `n` holds 42 |
| `describe("hello")` | `case String s` |
| `describe(Boolean.TRUE)` | `default` |

Here `Object` may hold an `Integer` or other types at runtime; `case int n` tests the corresponding conversion, while `case null` handles the absence of an object. **`default` must not be used to implicitly catch `null`.** When a `switch` selector is a reference, omitting `case null` normally throws `NullPointerException` on a null input. The Java 24 preview specification also describes **`MatchException`** cases when a `switch` considered exhaustive via primitive patterns encounters a null value outside the primitive domain; the safest approach remains handling `null` explicitly. See JLS section **14.11.1.1** and Oracle *Null case Labels*.

### Using `Integer` with a guard and a dedicated `null` branch

```java
static String classify(Integer amount) {
    return switch (amount) {
        case null               -> "no data yet";
        case int n when n < 0   -> "negative: " + n;
        default                 -> "non-negative";
    };
}
```

- `case null` handles an absent wrapper **before a primitive value is needed**.
- `case int n when n < 0` binds `n` only if the `Integer` → `int` test matches; the guard operates on `n` of type `int`.
- `default` handles the remaining non-negative values, **never replacing** `case null`.

With a **primitive selector**, such as `switch (intValue)`, Java has no `null` value to compare and forbids `case null` on that selector.

### `Boolean` and `boolean` cases

`Boolean` commonly has three application states: `true`, `false`, and `null`; primitive `boolean` has only two values. Java 24 preview allows both `boolean` and `Boolean` as `switch` selectors:

```java
static String approval(Boolean approved) {
    return switch (approved) {
        case null  -> "unconfirmed";
        case true  -> "approved";
        case false -> "rejected";
    };
}
```

Do not unbox `approved` to `boolean` before checking null; doing so leaves `case null` no chance to handle the absent value.

## 7. `null` in record patterns: subtle distinction with `instanceof`

Record patterns can extract record components. For wrapper-typed components, a **primitive pattern does not match if the component value is null**, whereas a **directly nested unconditional reference type pattern** can be **null-matching** under JLS rules.

```java
record Reading(Integer count) {}

static String inspect(Object candidate) {
    if (candidate instanceof Reading(int n)) {
        return "has count: " + n;
    }
    if (candidate instanceof Reading(Integer boxed)) {
        return boxed == null ? "count = null" : "count = " + boxed;
    }
    return "not a Reading";
}
```

Test cases:

| Passed value | `Reading(int n)` | `Reading(Integer boxed)` | Result |
| --- | --- | --- | --- |
| `new Reading(7)` | Matches, `n = 7` | Not evaluated | `has count: 7` |
| `new Reading(null)` | Does not match | Matches, `boxed = null` | `count = null` |
| `null` | Does not match | Does not match because outer record is null | `not a Reading` |
| `"text"` | Does not match | Does not match | `not a Reading` |

**Explanation:** `Reading(int n)` needs a primitive value from `Integer`; `null` cannot supply an `int`. Conversely, `Reading(Integer boxed)` has a reference component pattern matching the **exact** component type `Integer`, so in this *nested type pattern* position it can bind `null`.

This difference **does not contradict** `absent instanceof Integer x` returning false: that is a **top-level type pattern**; the JLS null-matching rule applies only to **eligible reference types directly nested inside a record pattern**. Even when a component can be null, **the overall record pattern does not match a null record reference**.

## 8. `when` guards can unbox `Boolean` and throw an exception

Pattern testing fails safely when a null wrapper cannot become a primitive. **Do not assume every operation inside `when` is automatically `null`-safe.**

The JLS allows a `case` guard to return `boolean` or **`Boolean`**; if the guard produces `Boolean`, Java **unboxes** it to decide the branch. A guard returning null throws **`NullPointerException`**.

```java
static String unsafeGuard(Object source, Boolean enabled) {
    return switch (source) {
        case null               -> "no data";
        case int n when enabled -> "allowed: " + n; // enabled = null throws NPE
        default                 -> "denied";
    };
}
```

Safe fix if only **`Boolean.TRUE`** means allowed:

```java
static String safeGuard(Object source, Boolean enabled) {
    return switch (source) {
        case null -> "no data";
        case int n when Boolean.TRUE.equals(enabled)
            -> "allowed: " + n;
        default -> "denied";
    };
}
```

`Boolean.TRUE.equals(null)` returns `false` without unboxing `enabled`. In real code, if `null` means "indeterminate state", handle that case with a dedicated branch or condition rather than treating it as `false`.

Beyond `when`, expressions like `if (enabled)`, `enabled && condition`, or `boolean b = enabled` also require attention to unboxing when `enabled == null`.

## 9. Behavior prediction table: match, non-match, or error

The following examples assume a **JDK 24** compiler with preview enabled. Lines marked as compile errors are counterexamples; do not include them directly in a runnable program.

| Expression / scenario | Result | Reason |
| --- | --- | --- |
| `int n = 10; n instanceof Integer` | `true` | Boxing `int` → `Integer`. |
| `short s = 10; s instanceof Number` | `true` | Boxing `short` → `Short`, reference widening → `Number`. |
| `int n = 10; n instanceof Long` | **Compile error** | No `int` → `Long` testing conversion via cross-wrapper boxing. |
| `Integer x = 10; x instanceof int` | `true` | Valid unboxing, exact. |
| `Integer x = null; x instanceof int` | `false` | Cannot bind primitive from null; pattern test fails. |
| `Integer x = null; x instanceof Integer` | `false` | Top-level reference type pattern does not match null. |
| `Integer x = null; int n = x;` | **`NullPointerException`** | Direct-assignment unboxing. |
| `Object o = Integer.valueOf(10); o instanceof int` | `true` | Checks wrapper via narrowing reference conversion, then unboxes. |
| `int n = 127; n instanceof byte` | `true` | Exact `int` → `byte` conversion for value 127. |
| `int n = 128; n instanceof byte` | `false` | 128 is out of `byte` range. |
| `int n = 16_777_217; n instanceof float` | `false` | `float` cannot represent this integer exactly. |
| `Integer x = null; switch (x)` with `case null` | Enters null branch | Explicit null handling before primitive pattern. |
| `when someNullableBoolean` with null `Boolean` | **`NullPointerException`** | Guard unboxes `Boolean`. |

**Remember:** primitive `instanceof` is an **exactness-checking test**, not equivalent to `(T) value` and not a "lenient" cast for every `Number` representation.

## 10. Runnable exercise on JDK 24

Create **`BoxingNullPatterns.java`**:

```java
public class BoxingNullPatterns {
    record Reading(Integer count) {}

    static String describe(Object value) {
        return switch (value) {
            case null      -> "NULL";
            case int n     -> "INT:" + n;
            case String s  -> "STRING:" + s;
            default        -> "OTHER";
        };
    }

    static String inspectRecord(Object value) {
        if (value instanceof Reading(int n)) {
            return "COUNT:" + n;
        }
        if (value instanceof Reading(Integer n)) {
            return n == null ? "COUNT:NULL" : "COUNT:" + n;
        }
        return "NOT_READING";
    }

    public static void main(String[] args) {
        int raw = 42;
        if (raw instanceof Integer boxed) {
            System.out.println("BOXED:" + boxed);
        }

        Integer present = 42;
        if (present instanceof int unboxed) {
            System.out.println("UNBOXED:" + unboxed);
        }

        Integer absent = null;
        System.out.println("NULL_PATTERN:" + (absent instanceof int n));
        System.out.println(describe(Integer.valueOf(9)));
        System.out.println(describe(null));
        System.out.println(inspectRecord(new Reading(null)));
        System.out.println(inspectRecord(new Reading(5)));
    }
}
```

Compile and run **with JDK 24 itself**:

```bash
java -version
javac -version
javac --enable-preview --release 24 BoxingNullPatterns.java
java --enable-preview BoxingNullPatterns
```

Expected output:

```text
BOXED:42
UNBOXED:42
NULL_PATTERN:false
INT:9
NULL
COUNT:NULL
COUNT:5
```

**Environment note:** `--enable-preview` is required at **both compile and run** for JEP 488. If using source-file mode on JDK 24, you can run `java --enable-preview --source 24 BoxingNullPatterns.java`. Do not use `javac --enable-preview --release 24` on a JDK 25/26/27 compiler to re-enable JDK 24 preview: a JDK only enables preview features for **the compiler's current release**.

If testing on **JDK 27**, use the JDK 27 compiler and runtime with `--enable-preview --release 27`, and recheck behavior against **JEP 532**; some dominance/exhaustiveness rules were refined in JDK 26. Do not ship Java 24 preview code as if it were a stable language/API feature across all newer JDKs.

## 11. Common errors, alternatives, and checklist

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `primitive patterns are a preview feature and are disabled by default` or equivalent | Preview not enabled for Java 24 | Use `--enable-preview --release 24` when compiling and `--enable-preview` when running on JDK 24; sync IDE/build/CI. |
| `NullPointerException` when `Integer` is null | Direct unboxing in assignment, arithmetic operator, or method call | Check null before unboxing; distinguish missing value from 0. |
| `NullPointerException` in `when` | `Boolean` guard returned null, Java unboxed to `boolean` | Use `Boolean.TRUE.equals(flag)` or an explicit null policy. |
| `switch` with null wrapper does not enter `default` | `default` is not a null label | Add `case null` when the selector is a nullable reference type. |
| `instanceof int` returns `false` despite holding a number | Incompatible runtime wrapper type or inexact testing conversion | Check static type, runtime type, and value range; do not assume every `Number` is an `Integer`. |
| Compile error with `int instanceof Long` | Boxing from `int` only goes to its matching wrapper `Integer`, never changing wrappers | Check intent; to test primitive numeric conversion, use the appropriate primitive type pattern. |
| Preview switch fails dominance or exhaustiveness after changing JDK | These rules were adjusted in previews JEP 530/532 | Compile/test specifically with the target JDK; consult release notes and the matching preview JLS. |

**When avoiding preview dependencies**, you can still use standardized pattern matching with reference types:

```java
static String portable(Object value) {
    if (value instanceof Integer boxed) {
        return "int value: " + boxed.intValue();
    }
    return value == null ? "missing data" : "other type";
}
```

This solution uses a reference type pattern (standardized since Java 16) and runs across many supported JDKs without enabling preview. Use primitive patterns when they make logic safer and clearer while accepting a version-specific policy.

**Review checklist:**

- [ ] Distinguish non-nullable primitives from nullable wrappers.
- [ ] Explain why `int` → `Integer` is boxing, while `int` → `Long` is not valid boxing.
- [ ] Explain why `Integer null instanceof int` returns `false`, whereas `int n = nullableInteger` can throw `NullPointerException`.
- [ ] Know how to use `case null` in `switch` with reference selectors and avoid null `Boolean` in `when`.
- [ ] Distinguish top-level type patterns from nested reference type patterns inside records regarding null-matching.
- [ ] Use `--enable-preview` with matching JDK 24 compiler/runtime; when changing JDKs, re-check the JEP and re-test.

## Official references

1. [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488) and [Oracle Java 24 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): status of the feature in JDK 24.
2. [Oracle Java 24 JLS preview — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): **section 5.7** (testing/exact conversions), **14.30** (patterns and null-matching), **14.11** (`switch`), and **15.20.2** (`instanceof`).
3. [Oracle Java 24 — Type Patterns](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html), [Pattern Matching with switch](https://docs.oracle.com/en/java/javase/24/language/pattern-matching-switch.html), and [Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html): concrete examples, null cases, guards, and dominance.
4. [Oracle Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) and [Oracle Java 27 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): **JEP 507/530/532**, feature remains in preview in Java 27.
5. [JEP 530 — Fourth Preview](https://openjdk.org/jeps/530) and [JEP 532 — Fifth Preview](https://openjdk.org/jeps/532): evolution of exactness and dominance rules across JDKs.
