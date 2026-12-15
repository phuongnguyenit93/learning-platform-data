# Primitive patterns in record patterns and data deconstruction

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Primitive Patterns.  
> **Goal:** understand how record patterns deconstruct data with `int`, `long`, `double`, ... components; distinguish standardized syntax from the primitive conversion mechanism previewed in JDK 24; write safe and upgrade-friendly code.

**Important version notice (2026-11-29):** `record patterns` have been a **standard feature since Java 21** (JEP 440), including extracting primitive components using their **exact declared type** or `var`. JDK 24 (JEP 488, *second preview*) extended this to allow using a **different primitive type** in a component pattern if the value converts without losing information. This extension remained in preview in JDK 25, 26, and 27. On **2026-11-11**, the Java development team announced halting work on *Primitive Types in Patterns, instanceof, and switch*, withdrawing the sixth preview draft and **planning removal in JDK 28**.

Accordingly, this lesson prioritizes **standard Java 21 record patterns** and explicit conversion checks; the JDK 24 preview section explains the syntax, compiles historical lesson code, and supports migrating existing usage. **Do not choose that preview syntax for new code meant to run long-term on future JDKs.** See [the announcement from the Java team on 2026-11-11](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) and [the Java 27 feature summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).

## 1. Concept map to grasp

| Concept | Example | Safe to rely on for new code? |
| --- | --- | --- |
| **Record class** | `record Point(int x, int y) {}` | Yes, standard since Java 16 |
| **Record pattern with matching component types** | `obj instanceof Point(int x, int y)` | Yes, standard since Java 21 |
| **Record pattern using `var` inference** | `obj instanceof Point(var x, var y)` | Yes, standard since Java 21; `x` and `y` are `int` |
| **Nested record pattern** | `box instanceof Box(Point(var x, var y))` | Yes, standard since Java 21 |
| **Type-converting primitive pattern** | `obj instanceof Sample(int n)` when `Sample` declares `long` | **No for new code**: preview from JDK 23–27, announced for removal in JDK 28 |
| **Range check before casting** | `n >= Integer.MIN_VALUE && n <= Integer.MAX_VALUE` | Yes, stable language mechanism |
| **Direct `instanceof` on primitive** | `longValue instanceof int i` | **No for new code**: part of the same preview branch announced for removal |

**Core distinction:** "a primitive appearing inside a record pattern" **does not mean** the entire pattern is preview. If the type pattern matches the component's declared type (or uses `var` to infer that exact type), the record pattern itself is supported in Java 21. JDK 24's addition is **testing conversions** between different types, such as `long` → `int` or `double` → `int`.

## 2. How do record patterns work?

A `record` is a data class defining *record components*. The compiler generates private final fields, accessors, and familiar methods like `equals`, `hashCode`, and `toString`; you can declare constructors, validate invariants on inputs, and add methods.

```java
record Position(int x, int y) {}

record Reading(String sensorId, long epochMillis, double celsius) {}
```

For `Position`, the accessors are `x()` and `y()`; they are **not** public fields accessed via `position.x`. Records have *shallow immutability* at the field reference level and do not automatically deep-copy mutable objects held in components.

A record pattern checks whether an object has the matching record type, and then matches each *component pattern* against the corresponding value (obtained via its accessor):

```text
Object candidate
      |
      v
Is candidate a Position?
      |
   +--+--+
   |     |
   no   yes
   |     |
  no    invoke accessors x(), y()
 match   |
         v
      match component patterns
         |
         v
   declare / bind x and y in valid scope
```

**Standard Java 21** example, runnable on JDK 21 and later without `--enable-preview`:

```java
public class PositionExample {
    record Position(int x, int y) {}

    static String describe(Object input) {
        if (input instanceof Position(int x, int y)) {
            return "x=" + x + ", y=" + y;
        }
        return "Not a Position";
    }

    public static void main(String[] args) {
        System.out.println(describe(new Position(3, 7)));
        System.out.println(describe("other type"));
    }
}
```

Output:

```text
x=3, y=7
Not a Position
```

Here `int x` matches the record's `int x` component, so no conversion test is required. Extraction happens inside the `if` branch when the pattern matches; `x` and `y` do not exist after the `if` statement unless the compiler can prove they are definitely assigned.

### 2.1. Using `var` to avoid repeating types

```java
record Reading(String id, long time, double celsius) {}

static void display(Object input) {
    if (input instanceof Reading(var id, var time, var celsius)) {
        // Compiler infers: String id, long time, double celsius.
        System.out.println(id + ": " + celsius + " °C @ " + time);
    }
}
```

`var` **does not cast**: it takes the declared type of the component at that position. If `time` is originally `long`, it stays `long` rather than turning into `int`. Use `var` only when variable names and usage are clear; write explicit types when the type carries important domain meaning.

### 2.2. Do not get component count or component order wrong

```java
record Range(int start, int end) {}
```

`Range(int start)` is **invalid** because the record has two components. The pattern `Range(int end, int start)` *can compile*, yet naming variables in the opposite order causes logic bugs. Pattern order relies on record declaration order, not on the variable names chosen by the developer.

## 3. Nested deconstruction: records containing records with primitives

One of the most durable uses is handling multi-level data without writing manual chains of accessor calls.

```java
public class NestedRecordExample {
    record Coordinate(double latitude, double longitude) {}
    record SensorReading(String sensorId, Coordinate location,
                         long epochMillis, double temperatureC) {}

    static String summary(Object input) {
        if (input instanceof SensorReading(
                String id,
                Coordinate(double lat, double lon),
                long millis,
                double temp)) {
            return id + " @ (" + lat + ", " + lon + ")"
                    + ", t=" + millis + ", temp=" + temp;
        }
        return "Not a valid sensor reading";
    }

    public static void main(String[] args) {
        Object input = new SensorReading(
                "S-01", new Coordinate(10.8, 106.7), 1_700_000_000_000L, 29.5);
        System.out.println(summary(input));
    }
}
```

All of `String id`, `double lat`, `double lon`, `long millis`, and `double temp` use exact component types, making this **standard Java 21** with no dependency on Java 24 preview.

Things to understand:

1. The outer pattern checks `SensorReading` and extracts its four components.
2. The `Coordinate(...)` pattern at the second position further inspects the `Coordinate` object's structure.
3. Variables `lat`, `lon`, `millis`, ... are bound only when the **entire pattern matches**.
4. A `null` reference in a position requiring a *nested record pattern* causes that pattern **not to match**; the possibility of a record holding a `null` reference component still needs validation or separate handling.
5. If an accessor throws an error during execution, pattern matching may complete abruptly with an exception as specified by the language; record patterns do not replace input error handling.

**When should you use it?** When inputs are well-typed objects such as internal DTOs, configuration, domain messages, coordinates, or event data. Patterns do not automatically solve JSON parsing, schema validation, or untrusted input control.

## 4. Record patterns in `switch`: domain models with multiple data kinds

Pattern matching for `switch` and record patterns are both standard features of **Java 21** (JEP 441 and JEP 440). Combining them with `sealed` models a known set of event types.

```java
public class DomainSwitchExample {
    sealed interface Event permits SampleReceived, DeviceReset {}

    record SampleReceived(String id, long timestamp, double value)
            implements Event {}

    record DeviceReset(String id, int reasonCode)
            implements Event {}

    static String explain(Event event) {
        return switch (event) {
            case SampleReceived(var id, long time, double value) ->
                    "Sample " + id + " @ " + time + " = " + value;
            case DeviceReset(String id, int code) ->
                    "Reset " + id + " code=" + code;
        };
    }

    public static void main(String[] args) {
        System.out.println(explain(new DeviceReset("S-01", 2)));
        System.out.println(explain(new SampleReceived("S-01", 1700L, 35.0)));
    }
}
```

The component patterns match the declared record types, so this is **not primitive conversion preview**. The compiler can verify *exhaustiveness* of the `switch` based on the permitted subtypes of the `sealed interface`. For a `null` selector value, a `switch` like this can throw `NullPointerException` if there is no matching `case null` branch; define `null` behavior according to your API contract.

## 5. What did the JDK 24 preview add?

In JDK 21, given `record Sample(long count) {}`, patterns `Sample(long n)` or `Sample(var n)` are valid. JDK 24 with JEP 488 allowed trying:

```java
// ONLY illustrates JDK 24 preview; not recommended in new code.
record Sample(long count) {}

static void inspect(Object value) {
    if (value instanceof Sample(int n)) {
        System.out.println("Within int range: " + n);
    }
}
```

`count` is `long` while `int n` requires a **`long` → `int` testing conversion**. During matching, only values exactly representable in `int` are accepted; the rest do not match.

Alongside record patterns, JEP 488 extended primitive type patterns in `instanceof` and `switch`. These extensions were **preview**, not finalized Java rules; as of 2026-11-11, development on that path was announced as discontinued.

### 5.1. Two conversion groups: always true and value-dependent

| From component to type pattern | Preserves all values? | Outcome for preview primitive pattern |
| --- | --- | --- |
| `byte` → `int` | Yes | Matches unconditionally |
| `int` → `long` | Yes | Matches unconditionally |
| `float` → `double` | Yes, preserves the float value as double | Matches unconditionally |
| `int` → `byte` | No | Matches only if within -128..127 |
| `long` → `int` | No | Matches only if within `Integer.MIN_VALUE`..`Integer.MAX_VALUE` |
| `double` → `int` | No | Matches only when finite, integral, and representable as int |
| `int` → `float` | No, may lose precision bits | Matches only when conversion is *exact* for the specific value |
| `long` → `double` | No, many large integers lose precision | Matches only when conversion is *exact* for the specific value |

This table describes **JDK 24 preview semantics** so learners understand safe conversion checks. Java's standard primitive conversions remain after the preview branch is removed; removal concerns **pattern syntax and matching mechanics**, not deleting existing primitive casting capabilities.

### 5.2. JDK 24 preview example reproducible on JDK 24

```java
// Preview24Example.java — experiment on JDK 24 only.
public class Preview24Example {
    record Measure(long sequence, double value) {}

    static void inspect(Object source) {
        if (source instanceof Measure(int seq, int whole)) {
            System.out.println("Representable as ints: "
                    + seq + ", " + whole);
        } else {
            System.out.println("Cannot extract as two exact ints");
        }
    }

    public static void main(String[] args) {
        inspect(new Measure(42L, 12.0));           // matches
        inspect(new Measure(42L, 12.75));          // does not match
        inspect(new Measure(2_147_483_648L, 12.0)); // does not match
    }
}
```

To compile/run on **JDK 24 specifically**:

```bash
java --version
javac --enable-preview --release 24 Preview24Example.java
java --enable-preview Preview24Example
```

This is **historical** JEP 488 study syntax. You cannot assume this file compiles on JDK 21 unchanged; nor should you treat `--enable-preview` as a way to keep the source intact when JDK 28 removes the feature. If using JDK 27 to examine the final preview state, both compiler and runtime must use preview configuration for **version 27**, not `--release 24` to enable an older JDK's preview on a newer compiler.

### 5.3. Why care about *exactness*?

In Java, an explicit primitive cast can alter a value **without throwing an exception**:

```java
int value = 1_000;
byte narrowed = (byte) value;
System.out.println(narrowed); // -24, information lost
```

Preview primitive type patterns attempted to avoid silently accepting lossy conversions. Yet for practical requirements, **range checks and business rules** remain more important than brief syntax. For example, a `double` monetary amount that happens to look integral is still not enough to treat as an integer currency unit; units, rounding, and precision must be defined right in the data model.

## 6. Stable alternative when type conversion is needed

Use **standard record patterns** to deconstruct and **explicitly check conditions** before casting. This works on Java 21+ and does not depend on preview primitive patterns.

```java
import java.util.Optional;

public class PortableMeasureExample {
    record Measure(long sequence, double value) {}
    record IntMeasure(int sequence, int value) {}

    static Optional<IntMeasure> toIntMeasure(Object source) {
        if (!(source instanceof Measure(var sequence, var value))) {
            return Optional.empty();
        }

        if (sequence < Integer.MIN_VALUE || sequence > Integer.MAX_VALUE) {
            return Optional.empty();
        }

        if (!Double.isFinite(value)
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            return Optional.empty();
        }

        return Optional.of(new IntMeasure((int) sequence, (int) value));
    }

    public static void main(String[] args) {
        System.out.println(toIntMeasure(new Measure(42L, 12.0)));
        System.out.println(toIntMeasure(new Measure(42L, 12.75)));
        System.out.println(toIntMeasure(new Measure(3_000_000_000L, 12.0)));
    }
}
```

Notable points:

- `var sequence` has type `long`; `var value` has type `double` matching the record. This is **standard** behavior with no preview conversion.
- Range conditions prevent truncation of `long` values when narrowing to `int`.
- `Double.isFinite` filters out `NaN` and infinities; `Math.rint(value)` is used to detect integral values in this example.
- The condition here serves the **business requirement "finite number, no fractional part, within int range"**. It does **not claim** full equivalence with every detailed rule of the preview *exact testing conversion*, such as when an application needs to distinguish `+0.0` and `-0.0` at the bit level.
- If financial data is required, prefer representing the smallest unit in an appropriate integer type or `BigDecimal` with explicit scale/rounding rules; do not rely on ad-hoc `double` comparisons.

**Simpler case:** for `record Count(int value) {}`, replace preview `Count(byte b)` with:

```java
record Count(int value) {}

static void check(Object input) {
    if (input instanceof Count(var n)
            && n >= Byte.MIN_VALUE
            && n <= Byte.MAX_VALUE) {
        byte narrowed = (byte) n;
        System.out.println(narrowed);
    }
}
```

This snippet is **standard Java 21**. It states the condition explicitly and stays safe when upgrading JDKs or when preview features are removed.

## 7. Distinguishing primitive components from wrapper components

```java
record A(int count) {}
record B(Integer count) {}
```

With `A(var count)`, the compiler infers `int`; a primitive component cannot be `null`. With `B(var count)`, the compiler infers `Integer`, which can still hold `null`. A record pattern does not automatically validate whether an `Integer` is non-null.

```java
record B(Integer count) {}

static int safeRead(Object input) {
    if (input instanceof B(var count) && count != null) {
        return count.intValue();
    }
    return 0; // or error policy per system contract
}
```

**Do not use `B(int n)` as a long-term substitute for `null` checking and unboxing.** Primitive patterns converting from wrappers belong to the same preview branch announced for removal. Transparent `null` handling prevents `NullPointerException` from unchecked unboxing.

## 8. Mistakes to avoid when using record patterns

| Common mistake | Why it happens | Solution |
| --- | --- | --- |
| Assuming `Point(int x, int y)` is preview in Java 24 | Confusing same-type components with primitive conversion patterns | Same-type syntax has been stable since Java 21 |
| Writing `record R(long value)` and using `R(int v)` in new code | Relying on JEP 488 preview and a branch announced for removal | Use `R(var v)` followed by explicit range check/cast |
| Getting the number of components wrong | Record patterns require component count to match the record definition | Re-read the record declaration, avoid guessing structure |
| Assuming `var` means `Object` or auto-converts `double` to `int` | `var` infers the **declared type** of the component | Verify each component type before using |
| Forgetting `null` handling in nested records | Nested record patterns do not match a `null` reference | Validate inputs or add handling branches |
| Casting `long`/`double` before checking | Information may already be truncated or rounded | Check the original value before casting |
| Passing `--enable-preview` for every record exercise | This flag is only needed for features actually in preview on that JDK | Enable only when studying preview features, omit in standard code |
| Treating JDK 27 preview as a finalized future API | Development of the primitive patterns branch has been discontinued | Read the 2026-11-11 announcement and prepare to remove the syntax |

**Note on `switch`**: patterns with conditional conversions do not cover the entire value domain, so when used in a `switch` expression, other cases or `default` are required for proper exhaustiveness. This does not replace business checks after extracting components.

## 9. Practice reading data and upgrade guidance

### Exercise A — identify durable syntax

Given:

```java
record SensorPoint(int x, int y) {}
record Sampling(long index, double value) {}
```

Determine which snippets are supported by Java 21:

```java
// A
if (obj instanceof SensorPoint(int x, int y)) { /* ... */ }

// B
if (obj instanceof Sampling(var n, var v)) { /* ... */ }

// C — JDK 24 preview; announced for removal in JDK 28
if (obj instanceof Sampling(int n, int v)) { /* ... */ }
```

**Hint:** A/B use exact component types or component inference. C requires testing `long` → `int` and `double` → `int` conversions.

### Exercise B — multi-level deconstruction

Create:

```java
record Coords(double lat, double lon) {}
record Sample(String id, Coords coords, int quality) {}
```

Write `if (input instanceof Sample(String id, Coords(double lat, double lon), int q))` to output data in the matching branch; test `coords == null` and inputs of other types. Write a version using `var` and verify that the compiler infers `double` and `int`.

### Exercise C — replace primitive preview with standard code

Suppose you maintain a JDK 24 application containing `Sample(long count)` and `if (obj instanceof Sample(int n))`. Write a version that:

1. Deconstructs with `Sample(var count)`.
2. Checks the range `Integer.MIN_VALUE` to `Integer.MAX_VALUE`.
3. Casts to `int` only afterward.
4. Runs boundary tests `-2_147_483_649L`, `-2_147_483_648L`, `2_147_483_647L`, `2_147_483_648L`.

### Exercise D — floating-point data and special numeric values

Test a record `Reading(double value)` with `12.0`, `12.75`, `Double.NaN`, `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY`, `-0.0`, and values outside `int` range. Write a clear business policy: which values convert, which cases fail, and whether the sign of zero is distinguished. Do not force every case through a naive cast.

### Upgrade checklist when encountering JDK 24 preview code

- Check the exact compiling JDK and running JVM versions; identify which parts use JEP 488 instead of standard record patterns.
- Replace primitive conversion patterns with **same-type/`var` record patterns + explicit checks**; verify behavior on boundary values.
- Inspect `--enable-preview` across compiler, runtime, IDE, CI, and test runners. **Remove the flag only** when no other preview feature requires it.
- Verify plans to move to JDK 28 or newer against release notes when that version ships; the 2026-11-11 announcement states the primitive patterns branch **is planned for removal**, not that it has already been removed from JDK 27.
- Re-test serialization, modules/classpath, dependencies, and new-JDK-specific APIs following normal upgrade procedures.

## 10. Official documentation

1. [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440) — standard since Java 21, used for foundational examples.
2. [Oracle Java 24 — Record Patterns](https://docs.oracle.com/en/java/javase/24/language/record-patterns.html) — `record pattern`, `var`, nested patterns; distinguishes the primitive preview part.
3. [OpenJDK JEP 488 — Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — goals and experimental scope in JDK 24.
4. [Oracle Java 24 — JLS preview specification](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — testing conversion and exactness in Java 24.
5. [Oracle Java 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html) — examples of primitive casts that can lose information.
6. [Oracle Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) and [JEP 532](https://openjdk.org/jeps/532) — confirms primitive patterns remained in **fifth preview** in JDK 27.
7. [Inside Java, 2026-11-11 — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — official announcement halting development and planning removal from JDK 28.

**Key takeaway:** In Java 24, using primitives inside record patterns has **two distinct meanings**: extracting a component using its **exact type** has been stable since Java 21, whereas **checking/converting to a different primitive type directly inside a pattern** belongs to the JEP 488 preview. With the November 2026 update, code meant for long-term maintenance should be built solely on the stable subset and explicit conversion checks.
