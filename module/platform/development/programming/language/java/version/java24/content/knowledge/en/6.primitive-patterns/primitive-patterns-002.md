# Comparing primitive type patterns and reference type patterns

> **Chapter:** Primitive Patterns  
> **Learning scope:** `JAVA_VERSION_JAVA24` — explore a useful capability when developing on newer JDKs, distinguishing standardized Java features from version-dependent mechanisms for safe adoption and upgrades.  
> **Updated:** 2026-11-29. `Primitive Types in Patterns, instanceof, and switch` is **Second Preview in JDK 24** (JEP 488) and **remains Fifth Preview in JDK 27** (JEP 532). Examples of already standardized *reference patterns* are presented separately so they can be used in long-term projects without enabling preview.

## 1. Why must we distinguish between the two kinds of type patterns?

In Java, a *type pattern* consists of a **type** and a **pattern variable**. When an input value matches the pattern, Java assigns the checked/converted value to that variable and makes it usable within the valid scope:

```java
// Reference type pattern: type String and variable text
if (value instanceof String text) {
    System.out.println(text.length());
}

// Primitive type pattern: type byte and variable small
if (number instanceof byte small) {
    System.out.println(small);
}
```

The two snippets look similar in form, yet their **matching** conditions differ:

- With `String text`, Java mainly checks whether the referenced object is a `String`. A reference type is determined by type relationships and the object's class at runtime.
- With `byte small`, Java checks whether the value can be converted to `byte` **exactly, without losing information**. An `int` holding `127` matches; `128` does not match even though the cast `(byte) 128` is still allowed by Java and produces a different result.

This feature is helpful when numeric data passes through pipelines, record processing, `switch`, or a type-validation step before narrowing a value range. It does not make every numeric cast safe by default: there must be a **successful check** and proper use of the pattern variable allowed by the compiler.

### 1.1. Version milestones: which features are stable and which are experimental?

| Feature | Release standardized / preview cycle | Status as of November 2026 |
|---|---|---|
| `instanceof` with **reference type patterns**, e.g., `obj instanceof String s` | Java 16, [JEP 394](https://openjdk.org/jeps/394) | **Standard**; usable without `--enable-preview`. |
| Pattern matching in `switch` with reference types, e.g., `case String s` | Java 21, [JEP 441](https://openjdk.org/jeps/441) | **Standard**; supports `when` guards and `case null` per specification. |
| Record patterns, including deconstructing components with `var` and appropriately typed patterns | Java 21, [JEP 440](https://openjdk.org/jeps/440) | **Standard**; distinct from JEP 488's new numeric conversion testing capability. |
| Primitive type patterns in `instanceof` / `switch` and extended `switch` selector types | Java 23: JEP 455 First Preview; Java 24: [JEP 488](https://openjdk.org/jeps/488) Second Preview | **Not standard in JDK 24.** |
| Same primitive patterns group in Java 25 | [JEP 507](https://openjdk.org/jeps/507), Third Preview | Still preview, not a standard API/syntax. |
| Same primitive patterns group in Java 26 | [JEP 530](https://openjdk.org/jeps/530), Fourth Preview | Updated definition of *unconditionally exact* conversions and `switch` *dominance* checks. |
| Same primitive patterns group in Java 27 | [JEP 532](https://openjdk.org/jeps/532), Fifth Preview | **Still preview**, no significant normative changes compared to the fourth round. |

A feature being in preview does **not** imply it will soon become standard. Production code needs a clear target version, a migration strategy, and testing on the exact supported JDK/distribution.

## 2. Direct comparison table

| Criterion | Reference type pattern | Primitive type pattern |
|---|---|---|
| Typical syntax | `String s`, `Number n`, `int[] a` | `byte b`, `int i`, `long l`, `float f` |
| Nature of the variable's type | Reference to an object/array, has methods, can participate in inheritance relationships. | Value of one of the eight primitive types; not an object, no instance methods. |
| Which code is already stable? | `instanceof` Java 16+; `switch` Java 21+. | Primitive type pattern extensions remain preview through JDK 27. |
| Match check | Object can be converted via a valid type check (e.g., `Object` to `String`). | Value can be converted to the target primitive type via an **exact** *testing conversion*. |
| Non-matching cases | For example, an `Integer` does not match `String s`. | For example, `int 128` does not match `byte b`; `float 3.5f` does not match `int i`. |
| `null` | `null` does not match type patterns in `instanceof`; in `switch` it can be handled with `case null`. | Primitive values have no `null`; if the source is a nullable reference, `null` cannot match a primitive pattern. |
| Conversion via boxing/unboxing | Testing conversion rules permit certain combinations, but the result must still be valid. | Can check wrapper ↔ primitive through allowed conversions; not every type pair is convertible. |
| `record` | `record Point(int x)` can be matched by `Point p` (a reference pattern). | A component pattern can test numeric conversion, e.g., `Point(byte x)` when the component is `int` — this part is preview. |
| `switch` | Branches by object type such as `case String s`. | Branches by exactly convertible value, e.g., `case byte b` on an `int` selector. |
| Important limitation | Generic type erasure: cannot check all type arguments at runtime. | Loss of magnitude, precision, range, or sign during conversion can cause the pattern **not to match**. |

**Note:** Although they differ in variable kind, both use the JLS specification's *testing conversion* rules in extended contexts. Do not interpret a reference pattern as merely "comparing class names" or a primitive pattern as merely "comparing bit widths". For instance, `int` and `float` are both 32 bits, yet many `int` values cannot be stored accurately as `float`.

## 3. Reference type patterns: understanding runtime types and variable scope

### 3.1. `instanceof String s` is standard syntax

File `ReferencePatternDemo.java`:

```java
public class ReferencePatternDemo {
    static String describe(Object raw) {
        if (raw instanceof String text && !text.isBlank()) {
            return "String of length " + text.length() + " chars";
        }
        if (raw instanceof Integer number) {
            return "Boxed integer: " + number;
        }
        return raw == null ? "null" : "Other type";
    }

    public static void main(String[] args) {
        System.out.println(describe("Java"));
        System.out.println(describe(Integer.valueOf(42)));
        System.out.println(describe(null));
    }
}
```

When `raw instanceof String text` succeeds, `text` has **compile-time type `String`** and is only available within the scope permitted by *flow scoping*. The condition `&& !text.isBlank()` is valid because Java knows `text` is definitely assigned on the right-hand side of `&&` if the left-hand side is true.

The code above uses features standardized since Java 16, so it can compile without enabling preview:

```bash
javac --release 21 ReferencePatternDemo.java
java ReferencePatternDemo
```

Using `--release 21` is an example for a Java 21 baseline; if your project supports another version, set the level according to your compatibility contract. The compiler must support that `--release` level.

### 3.2. Reference patterns in `switch` are standard since Java 21

```java
static String describeValue(Object value) {
    return switch (value) {
        case null -> "No data";
        case String s when !s.isBlank() -> "Text: " + s;
        case String s -> "Empty text";
        case Integer i -> "Integer: " + i;
        case Number n -> "Number: " + n;
        default -> "Other type";
    };
}
```

Branches are evaluated in order; `case Integer i` must appear **before** `case Number n` because `Number` covers every `Integer`. Putting the broader branch first makes the specific branch **dominated**, and the compiler reports an error. `case null` explicitly handles an absent value of the reference selector.

An array `int[]` is also a **reference type**, even though its elements are primitives. Therefore `case int[] values` is not a primitive type pattern in the sense of JEP 488.

### 3.3. Generic types are a general limitation of reference patterns

```java
Object data = java.util.List.of("a", "b");

if (data instanceof java.util.List<?> values) {
    System.out.println(values.size());
}
```

You cannot arbitrarily replace `List<?>` with `List<String>` to assert the element type: Java erases most generic type argument information at runtime (*type erasure*). This is an issue of reference patterns and Java generics, not something solved solely by primitive patterns.

## 4. Primitive type patterns: checking **exact** convertibility

### 4.1. How is it different from a regular cast?

```java
int amount = 128;

byte forced = (byte) amount;
System.out.println(forced); // -128: information lost

if (amount instanceof byte checked) {
    System.out.println(checked);
} else {
    System.out.println("Cannot be represented exactly as byte");
}
```

The cast `(byte) amount` is a **narrowing cast**: Java accepts the syntax even though data is lost. The primitive pattern `byte checked` matches only if converting from `int` to `byte` **loses no information** for the *actual value*. For `128`, the `else` branch runs. For `127`, the `if` branch runs and `checked` is bound to `127`.

The rule is called an **exact testing conversion**: the conversion must preserve the information of the tested value and throw no exception. "Exact" is not synonymous with "widening conversion" or "having the same bit count".

### 4.2. Behavior table of common conversions

| Source and test target | Sample result | Explanation |
|---|---|---|
| `int 127` → `byte b` | **Matches** | 127 is within `byte` range and preserves its value. |
| `int 128` → `byte b` | **Does not match** | `byte` cannot represent 128. |
| `int -1` → `byte b` | **Matches** | `-1` is exactly representable as `byte`. |
| `int` → `long l` | **Always matches** | Every `int` converts exactly to `long`. |
| `int` → `double d` | **Always matches** | `double` represents every `int` value exactly. |
| `int 16_777_216` → `float f` | **Matches** | This value is exactly representable as `float`. |
| `int 16_777_217` → `float f` | **Does not match** | `float` rounds and loses one unit in this range. |
| `float 3.0f` → `int i` | **Matches** | Value is an integer and within `int` range. |
| `float 3.5f` → `int i` | **Does not match** | Converting to `int` would lose the fractional part. |
| `float` → `double d` | **Always matches** | The binary value of `float` is preserved when converted to `double`. |
| `long` → `double d` | **Value-dependent** | Many large `long` values lose precision when converted to `double`. |
| `boolean` → `int i` | **No valid testing conversion** | Not two convertible numeric types; rejected at compile time. |

In conversions involving `float` and `double`, there are also edge cases such as `NaN`, infinities, and negative zero (`-0.0`). When strict information preservation is required, consult **JLS §5.7.1** for your exact JDK release rather than merely checking a min/max range.

### 4.3. `instanceof` can only check, or both check and declare a variable

With the primitive preview, the two forms serve different purposes:

```java
int raw = 16_777_217;

// Only asks if exact conversion is possible; creates no variable:
System.out.println(raw instanceof float);  // false
System.out.println(raw instanceof double); // true

// Checks and extracts the converted value if successful:
if (raw instanceof double exact) {
    System.out.println("double = " + exact);
}
```

`instanceof float` here is a **type comparison**, whereas `instanceof double exact` is **pattern matching** with variable `exact`. Both using `instanceof` on a primitive expression and using primitive patterns in this context remain in preview through JDK 27.

### 4.4. Complete example using primitive patterns

File `PrimitivePatternDemo.java`:

```java
public class PrimitivePatternDemo {
    static String classify(int value) {
        if (value instanceof byte small) {
            return "Can be stored as byte: " + small;
        }
        return "Needs a type wider than byte: " + value;
    }

    static String label(int value) {
        return switch (value) {
            case byte small when small >= 0 -> "Non-negative byte: " + small;
            case int original -> "Other int value: " + original;
        };
    }

    public static void main(String[] args) {
        System.out.println(classify(127));
        System.out.println(classify(128));
        System.out.println(label(30));
        System.out.println(label(-2));
    }
}
```

Expected output:

```text
Can be stored as byte: 127
Needs a type wider than byte: 128
Non-negative byte: 30
Other int value: -2
```

In `switch`, `case byte small when small >= 0` checks both **representability as byte** and the **guard condition**. `case int original` is placed last, matching all remaining `int` values and ensuring exhaustiveness. Swapping the order of these two branches can cause the `byte` branch to be *dominated*.

## 5. Boxing, unboxing, and `null`: the intersection of the two pattern kinds

### 5.1. Primitives are not wrappers

`int` is a primitive type; `Integer` is a **reference type** that can wrap an `int` value. Both appear in patterns, yet the resulting bound variable differs in kind:

```java
Object boxed = Integer.valueOf(42);

// Standard reference pattern:
if (boxed instanceof Integer number) {
    System.out.println(number.intValue());
}

// Preview primitive pattern: testing conversion can
// check the wrapper type and then unbox the value.
if (boxed instanceof int number) {
    System.out.println(number + 1);
}
```

In the first branch, `number` is `Integer`. In the second branch, `number` is `int`. For a source variable of type `Object`, the compiler must find a **valid testing conversion** to check and perform if successful; do not conclude that any `Number` will automatically convert to any numeric type.

The reverse direction can also appear in preview:

```java
int source = 42;

if (source instanceof Integer wrapped) {
    System.out.println(wrapped.intValue());
}
```

Even though the **target pattern is the reference type `Integer`**, the input expression is primitive `int`, so this use of `instanceof` still depends on preview feature JEP 488/532. Do not confuse it with `Object obj instanceof Integer wrapped`, which is already standard.

### 5.2. When the source may be `null`

```java
Integer boxed = null;

if (boxed instanceof Integer ref) {
    System.out.println("Reference: " + ref);
}

if (boxed instanceof int primitive) {
    System.out.println("Primitive: " + primitive);
}
```

Neither condition **matches** `null`. A primitive pattern does not automatically convert `null` to `0`, and checking with `instanceof` is not a way to force unchecked unboxing. If you write `int n = boxed;` directly, unboxing when `boxed == null` will throw a `NullPointerException`.

In a `switch` with a reference-type selector, handle `case null` explicitly, then place the pattern branches as needed. When the selector has a primitive type, `null` cannot be a selector value.

## 6. Record patterns: distinguishing **primitive components** from **primitive checks**

Record patterns **have been standard since JDK 21**. What needs to be distinguished is:

1. A record having a **component declared with a primitive type** — this is not new.
2. A record pattern **checking a conversion between different primitive types** for a component — this is the JEP 488 preview extension.

```java
record Reading(double temperature) {}

static void inspect(Reading reading) {
    // Standard JDK 21+ record pattern:
    if (reading instanceof Reading(var value)) {
        System.out.println("double source: " + value);
    }

    // Preview in JDK 24–27: binds double component
    // into int only if the conversion is exact.
    if (reading instanceof Reading(int whole)) {
        System.out.println("Integral temperature: " + whole);
    } else {
        System.out.println("Not an integer representable by int");
    }
}
```

With `new Reading(22.0)`, the `int whole` branch matches. With `new Reading(22.5)`, that branch does not match; with `new Reading(Double.NaN)`, NaN is not treated as the integer `0` just because a numeric cast would yield `0`. The variable `whole` exists only in the branch where the check succeeded.

To avoid preview on Java 21+, you can extract the component and then apply your rounding/bounds policy using stable APIs. When comparing financial data is required, do not replace `BigDecimal` with primitive patterns because decimal precision requirements are a separate problem.

## 7. `switch`: applying patterns, exhaustiveness, and dominance

### 7.1. `switch` on objects: standard code

```java
static String referenceSwitch(Object input) {
    return switch (input) {
        case null -> "null";
        case String s -> "String: " + s;
        case Integer i -> "Integer: " + i;
        default -> "Other";
    };
}
```

This classifies **object types** and handles `null`. Reference-type branches like those above have been stable since Java 21; no primitive preview is needed.

### 7.2. `switch` on numeric values: conversions must be exact

```java
static String numericSwitch(double input) {
    return switch (input) {
        case int whole -> "Fits in int: " + whole;
        case double original -> "Keep double: " + original;
    };
}
```

If `input = 23.0`, `case int whole` matches because converting to `int` loses no information. If `input = 23.5`, the `int` branch does not match and the `double` branch receives the original value. Similarly, `switch` can have selectors `long`, `float`, `double`, `boolean` within the preview scope. Before using them, verify the exact `case` literal types compatible with the selector per the JLS.

Related concepts:

| Concept | With reference patterns | With primitive patterns |
|---|---|---|
| **Exhaustiveness** | Uses `default`, catch-all pattern, sealed hierarchy, etc., depending on selector type. | An unconditionally exact conversion pattern like `case double d` for a `double` selector can cover all values; `case int i` on a `double` selector cannot. |
| **Dominance** — earlier branch shadows later ones | `case Number n` before `case Integer i` makes the latter unreachable. | `case int i` before `case byte b` on an `int` selector can shadow the `byte` branch, since any value matching `byte` also matches `int`. |
| **Guards** — `when` | `case String s when s.length() > 3` adds a condition to the branch. | `case byte b when b >= 0` combines exact checking with a business condition. |
| **Null handling** | `case null` when the selector has a reference type. | Primitive selectors have no `null`; if the selector is a wrapper, `null` must be considered separately. |

**Version change note:** JDK 26 (JEP 530) adjusted the definition of `unconditional exactness` and dominance checking; JDK 27 continues using those updated rules. Therefore do not take a `switch` branch-ordering example from the JDK 24 preview as proof that it will always compile on JDK 27. In real examples, place specific branches before general ones and run compilation tests on the target JDK.

### 7.3. Two incorrect examples to know

**Error 1 — missing exhaustive coverage for a numeric selector (preview):**

```java
static String wrong(double input) {
    return switch (input) {
        case int i -> "int: " + i;
        // ERROR: does not cover doubles that cannot convert exactly to int.
    };
}
```

Add `case double d -> ...` or an appropriate `default` branch to cover unhandled values.

**Error 2 — specific branch after general branch:**

```java
static String wrongOrder(int input) {
    return switch (input) {
        case int i -> "Any int";
        case byte b -> "Byte: " + b; // dominance ERROR
    };
}
```

The compiler rejects an unreachable branch. Fix by placing `case byte b` before `case int i` when you truly want to classify values that fit in a `byte`; `case` ordering is part of the semantics.

## 8. How to compile and run for the right version

### 8.1. Standard reference pattern code

For `ReferencePatternDemo.java` in section 3, use a JDK supporting the Java 21 baseline:

```bash
java --version
javac --version
javac --release 21 ReferencePatternDemo.java
java ReferencePatternDemo
```

You do not need `--enable-preview` merely because you use `instanceof String s`, `case Integer i`, or standard Java 21 record patterns. If the source uses another independent preview feature, evaluate flags for that feature.

### 8.2. Primitive preview code in JDK 24

Only when you need to study and maintain preview features **on JDK 24 itself**:

```bash
# Use java and javac that actually belong to JDK 24
javac --enable-preview --release 24 -Xlint:preview PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
```

`-Xlint:preview` provides specific warnings about where preview features are used; it **does not replace** `--enable-preview`. For the other primitive pattern snippets in this article, use the same compilation approach if running on JDK 24.

### 8.3. Primitive preview code on current JDK 27

When experimenting with the feature on JDK 27:

```bash
# Use java and javac that actually belong to JDK 27
javac --enable-preview --release 27 -Xlint:preview PrimitivePatternDemo.java
java --enable-preview PrimitivePatternDemo
```

Every command with `--release 27` requires a compiler supporting that release. Do not use JDK 27's `javac` with `--enable-preview --release 24` to re-enable JDK 24 preview. Class files compiled with preview are tied to the corresponding JDK version; when upgrading, you must **recompile and retest**.

## 9. Choosing an approach in an actively developed application

| Problem | Recommended direction for stable code | When to consider primitive preview? |
|---|---|---|
| Identifying payload type `String`, `Integer`, `record` | Standard `instanceof` / `switch` reference patterns. | Almost never needed if only classifying object types. |
| Checking if an `int` fits in a `byte` | `value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE`. | Want to try `value instanceof byte b` and immediately use the verified variable, on a JDK supporting preview. |
| Handling `int` and `float` without losing bits | Explicitly check exact representability, use an appropriate type, and test boundary values. | Want to use primitive patterns for specification-compliant *testing conversion* without hand-coding rules. |
| Extracting data from a `record` containing integers/floats | Standard record pattern with `var` and checks on extracted values. | Want to test a different primitive type right inside a nested pattern. |
| Branching data by value range | `if/else`, guards, standard `switch` depending on type and version. | Want to use `case byte b`, `case int i`, or a `double` selector in preview. |
| Public library needing to run across multiple Java baselines | Use standard language features at the lowest supported baseline. | Experimental code should be isolated in a separate module/branch, never forcing users to enable preview unexpectedly. |

**Preview-independent alternative** for the byte-range check problem:

```java
public class StableByteCheck {
    static boolean fitsByte(int value) {
        return value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE;
    }

    static void printByteIfPossible(int value) {
        if (fitsByte(value)) {
            byte small = (byte) value; // Guaranteed within byte range
            System.out.println(small);
        }
    }
}
```

This solution is compatible with many JDKs supporting traditional Java. For floating-point conversions, do not assume `(int) (float) x == x` always proves an exact conversion: a cast to `int` can **saturate** when out of range and hide data loss. You must test boundary values, non-exact values, and follow the JLS.

### 9.1. Do not infer performance gains

Primitive patterns help **express type-conversion safety conditions**, not promise faster processing speed or better vectorization than `if`/range checks. With Java 24's Stream Gatherers, Class-File API, virtual threads, AOT, or post-quantum cryptography libraries, primitive patterns can only assist with value-checking/conversion logic if the application uses them; performance, compatibility, and security of each component still need separate testing.

## 10. Exercises and suggested answers

**Exercise 1 — Distinguish runtime type from numeric exactness.** Given:

```java
Object obj = Integer.valueOf(128);
int number = 128;
```

Predict `obj instanceof Integer i`, `obj instanceof String s`, and `number instanceof byte b`. **Hint:** matches, does not match, does not match, respectively. Variable `i` has a reference type; variable `b` is primitive and holds a value only when the check succeeds.

**Exercise 2 — Precision of `float`.** Explain why `16_777_216 instanceof float` (with an `int` variable holding that value) differs from `16_777_217 instanceof float`. **Hint:** `float` has limited significand precision; two consecutive `int` values are not necessarily both representable.

**Exercise 3 — Find dominance in `switch`.** Try moving `case int original` before `case byte small when ...` in `PrimitivePatternDemo`. **Hint:** the general branch can shadow the following branch; the compiler rejects it rather than silently accepting it.

**Exercise 4 — Record pattern and null.** With `Reading(22.0)`, `Reading(22.5)`, and `Reading(Double.NaN)`, determine which ones match `Reading(int whole)`. Then try `Reading reading = null`. **Hint:** a `null` record does not match a record pattern; `double` values that cannot convert exactly to `int` also do not match.

**Exercise 5 — Migration.** A project using JDK 24 and `case byte b` must move to JDK 27. **Hint:** consult JEP 532, use the proper `--enable-preview --release 27`, recheck `dominance/exhaustiveness`, build, and test on the target runtime. If the project does not permit preview features, replace them with standard range checks and `if`/`switch` branches.

## 11. Common errors and how to resolve them

| Symptom | Reason | Resolution |
|---|---|---|
| `patterns in switch ... are a preview feature` or similar error | Primitive pattern uses a preview feature without the compiler enabling it. | Ensure you use the exact JDK 24/25/26/27 compiler, adding `--enable-preview` and matching `--release`. |
| `invalid source release` / `preview language features are only supported for release ...` | Mixing a newer compiler's preview flag with an older release. | Use the JDK matching the preview version you want to verify, or migrate the source to the newer preview. |
| `cannot find symbol` for a pattern variable | Variable is used outside the scope where the compiler proves it is assigned. | Use only after a successful condition; watch `&&`, `||`, `!`, and flow scoping. |
| `switch` reports not exhaustive | Some values do not match an exact conversion branch. | Add a covering branch (e.g., `case double d` for a `double` selector), check semantics. |
| `case label is dominated` | A broader pattern already covers a subsequent branch. | Place narrower branches first, remove unreachable branches, or adjust design. |
| Value after ordinary cast differs from before | Conversion lost range, precision, or sign. | Use exact conversion checks (preview) or stable validation before casting. |
| `null` causes an error when assigning a wrapper to a primitive | Direct unboxing of a `null` reference. | Check `null` explicitly, supply a business default, or use an appropriate type. |
| Generic pattern cannot verify `List<String>` | Java generics type erasure. | Use a reifiable type pattern like `List<?>` and check elements separately. |

## 12. Official references

1. [OpenJDK — JEP 488: Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — status in Java 24.
2. [Oracle Java SE 24 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/24/language/primitive-types-patterns-instanceof-switch.html) — concepts and examples of the Second Preview round.
3. [Java SE 24 — JLS Supplement for Primitive Patterns (Second Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — `testing conversion` and exact checking rules in Java 24.
4. [Oracle Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — current status.
5. [OpenJDK — JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — preview round in Java 27.
6. [Java SE 27 — JLS Supplement for Primitive Patterns (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — exactness, dominance, and updates compared to older JDKs.
7. [Oracle Java SE 27 — Type Patterns](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html), [Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html) — comparing reference/primitive and record components.
8. [Oracle Java SE 27 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html), [Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html) — exactness/dominance checking examples.
9. [Oracle Java SE 27 — Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — history of JEP 455 → 488 → 507 → 530 → 532.
10. [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — how to compile/run preview features for the right version.

> **Recommended scope:** When building long-lived applications, use reference type patterns standardized in Java 16/21 and explicit numeric checks if you must support multiple JDKs. Primitive type patterns remain worth experimenting with, yet as of this update they are **not a stable language feature in Java 27**; manage preview dependencies, test edge cases, and prepare for potential syntax/rule changes in future releases.
