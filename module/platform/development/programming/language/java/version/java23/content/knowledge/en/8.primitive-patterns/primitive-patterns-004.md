# Type patterns with primitive types

## Objectives

After this lesson, you will be able to:

- Explain what problem type patterns with primitive types, proposed in Java 23, aimed to solve.
- Recognize the preview syntax that appeared from JDK 23 to JDK 27 and understand its exact numeric conversion principle.
- Distinguish the finalized parts of pattern matching from the primitive patterns feature withdrawn from the JDK 28 roadmap.
- Choose stable Java idioms for checking object types, classifying values, and controlling numeric conversions.

## Current status to know first

**Primitive type patterns never became a stable Java feature.** This feature first appeared as a preview in JDK 23 and continued in preview through JDK 24, 25, 26, and 27. As of 29-11-2026, JDK 27 still records it as the fifth preview (JEP 532).

On 09-11-2026, Project Amber design representatives announced that development of *Primitive Types in Patterns, instanceof, and switch* is stopping. The planned JEP for a sixth preview will be withdrawn and the feature will be removed from JDK 28. The announcement clearly states that code using this feature will no longer be supported in JDK 28, even when `--enable-preview` is enabled.

Therefore, the preview syntax below only helps you understand the Java 23–27 proposal and read legacy experimental code. Do not put primitive type patterns into new application code, do not treat them as a stable part of the language, and remove them before upgrading to JDK 28.

## What is a type pattern?

A type pattern combines a data type with a pattern variable. When a value matches the specified type, Java creates the pattern variable holding the checked and appropriately converted value. This syntax merges type checking and value extraction into a single expression.

For reference types, pattern matching for `instanceof` has been stable since JDK 16. The following example can be used in current JDK releases without enabling preview:

```java
static void printText(Object value) {
    if (value instanceof String text) {
        System.out.println(text.toUpperCase());
    }
}
```

If `value` refers to a `String` object, the variable `text` is created with type `String` and can be used inside the `if` branch. If it does not match, the branch body is not executed.

Primitive type patterns extended that idea to primitive types such as `byte`, `short`, `int`, `long`, `float`, `double`, `char`, and `boolean`. However, this was a preview extension and has now been announced for withdrawal from the roadmap.

## How did primitive type patterns work?

In the JDK 23–27 previews, a primitive type could be written together with a pattern variable in a pattern context. The example below illustrates the syntax introduced in the JDK 23 documentation:

```java
float amount = 1000.01f;

if (amount instanceof float original) {
    System.out.println("float: " + original);
}

if (amount instanceof double widened) {
    System.out.println("double: " + widened);
}

if (amount instanceof int whole) {
    System.out.println("int: " + whole);
}
```

This is preview code for recognition when reading older examples, not recommended code for new projects. Under the proposal's rules:

- `amount instanceof float original` matches because the value already has type `float`.
- `amount instanceof double widened` matches because converting from `float` to `double` preserves the value.
- `amount instanceof int whole` does not match `1000.01f`, because converting to `int` discards the fractional part and alters the value.

Unlike regular numeric casting, a primitive type pattern checks whether an exact conversion is possible before creating the pattern variable. If the conversion loses information, the pattern does not match. For this reason, this pattern was proposed as a way to perform safe numeric conversion checks.

### Exact numeric conversions

To understand the example, distinguish two groups of conversions:

- **Lossless conversions:** the target value represents the source value exactly. For example, every `float` value can be represented exactly as a `double`.
- **Potentially lossy conversions:** the target value cannot represent the source value exactly. For example, converting `1000.01f` to `int` drops the fractional part; converting a large `int` to `byte` can exceed the representable range of `byte`.

The primitive patterns proposal used conversion exactness to decide whether a pattern matches. It did not simply perform a cast and accept a truncated or overflowed result. The concept of *exact numeric conversion* was a key design point of the feature, and also the issue that led the language team to halt development until Java's numeric design direction becomes clearer.

## Contexts that were extended

The scope of the proposal went beyond a single `instanceof` expression. Across previews, the feature aimed to allow primitive patterns in pattern matching contexts and extend `instanceof` and `switch` to primitive types.

### `instanceof` with primitive types

The proposal allowed checking whether a primitive value could convert exactly to a target primitive type, then assigning the converted value to the pattern variable. The `float` example in the previous section illustrates this case.

In stable Java, `instanceof` checks relationships between reference types. You cannot write `someInt instanceof int i` in stable Java code. When checking a wrapper object such as `Integer`, you can still use stable reference pattern matching:

```java
Object value = Integer.valueOf(42);

if (value instanceof Integer number) {
    System.out.println(number + 1);
}
```

Note: this example checks the class of the `Integer` object. It does not check whether an `int` value can convert exactly to `byte`, `short`, or another primitive type.

### `switch` with primitive values

The proposal also extended `switch` to handle primitive types, including `long`, `float`, and `double`, while allowing primitive type patterns and `when` guards. A preview example previously illustrated in Java documentation:

```java
static String rating(double score) {
    return switch (score) {
        case 0d -> "0 points";
        case double value when value > 0d && value < 2.5d -> "Low";
        case double value when value >= 2.5d && value < 5d -> "Fair";
        case 5d -> "Maximum";
        default -> "Invalid";
    };
}
```

This snippet belongs to the primitive patterns preview. Do not use it as an example of stable `switch`. In stable Java, `switch` still supports traditional selector types such as `byte`, `short`, `char`, `int`, wrappers `Byte`, `Short`, `Character`, `Integer`, `String`, and `enum`; pattern matching in `switch` has been stable for reference types since JDK 21.

### Primitive patterns inside record patterns

Another extension direction was checking primitive types directly when deconstructing record components. The conceptual example below illustrates a record with a `double` component checked using an `int` pattern:

```java
record Measurement(double value) {}

// Illustrative syntax from the primitive patterns preview:
Object measurement = new Measurement(12.0);
if (measurement instanceof Measurement(int whole)) {
    System.out.println(whole);
}
```

Under the preview design, the pattern matches only if the component value can convert exactly to `int`. Record patterns in general have been stable since JDK 21, but placing a primitive type pattern such as `int whole` in a component pattern belonged to the withdrawn preview. You can use a stable `var` pattern to extract the component in its declared type, then check the conversion yourself if needed.

## Version history and withdrawal decision

| JDK | JEP | Status |
|---|---|---|
| 23 | JEP 455 | First preview. |
| 24 | JEP 488 | Second preview. |
| 25 | JEP 507 | Third preview. |
| 26 | JEP 530 | Fourth preview; further clarified exact conversion and dominance rules. |
| 27 | JEP 532 | Fifth preview; JDK 27 documentation still marks it as preview. |
| 28 | — | The design team announced withdrawal of the sixth preview and removal of the feature from JDK 28, even when preview is enabled. |

The withdrawal decision was published in the 09-11-2026 announcement by language design leads. The stated reason is that Project Valhalla is researching a new numerics model for Java, potentially including user-defined numeric types. Those new numeric types will also need exact conversion rules. Locking down the current understanding of `exact numeric conversion` too early might make the design incompatible with that direction.

The announcement also mentioned plans to develop another feature named *Constant Patterns*. That direction may continue part of the work on supporting primitive values in `switch`, but it is a separate design. At the time of writing, do not treat this plan as a finalized feature or a complete replacement for primitive type patterns.

## Stable Java idioms today

Because primitive patterns have been withdrawn from the JDK 28 roadmap, use finalized constructs to express program intent clearly.

### Checking wrapper types with pattern matching

When input is actually an object that may belong to several wrapper classes, use reference type patterns in `switch`:

```java
static String describe(Object value) {
    return switch (value) {
        case Integer number -> "Integer: " + number;
        case Long number -> "Long: " + number;
        case Double number -> "Double: " + number;
        case null -> "null";
        default -> "Other type";
    };
}
```

This is pattern matching for reference types, usable in stable Java since JDK 21. When a primitive value is passed into an `Object` parameter, Java boxes it into its corresponding wrapper. Matching `Integer` only matches an `Integer` object; it does not automatically convert a small `Long` into an `Integer`.

### Deconstructing records with primitive components

Record patterns have been stable since JDK 21. If you only need to read a component in the record's declared type, use a `var` pattern:

```java
record Measurement(double value) {}

static String describe(Object input) {
    return switch (input) {
        case Measurement(var value) -> "Value: " + value;
        case null -> "null";
        default -> "Not a Measurement";
    };
}
```

The variable `value` has its type inferred from the record's `double` component. If business rules require converting that value to `int`, check the range and fractional part explicitly.

### Checking numeric conversions with explicit conditions

The following example converts `double` to `int` when the value is finite, within the `int` range, and has no fractional part:

```java
import java.util.OptionalInt;

static OptionalInt toIntIfWhole(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}
```

`Math.rint` returns the nearest integer value as a `double`; comparing against the original value detects fractional parts. Checking `Double.isFinite` excludes `NaN` and infinities, while the two comparisons ensure the value lies in the `int` range before casting. This is specific checking logic for a whole `double` value within the `int` range; for other type pairs, construct conditions suited to their ranges and precisions.

If you only need to convert `long` to `int` and want overflow detection, Java provides `Math.toIntExact(long)`. This method throws `ArithmeticException` when the value lies outside the `int` range:

```java
long count = 2_000_000_000L;
int narrowed = Math.toIntExact(count);
```

### Using stable `switch` for supported types

If the value is an `int` and needs to be classified by constants, use a traditional `switch` or switch expression:

```java
static String status(int code) {
    return switch (code) {
        case 0 -> "Success";
        case 1, 2 -> "Warning";
        default -> "Unknown";
    };
}
```

For `double` values requiring range classification, use `if`/`else` and check `Double.isFinite` when the business domain rejects `NaN` or infinities. If there are many business branches, you can first map the value to a classification `enum` and then `switch` on the enum. This keeps value-range logic and branch-handling logic clear.

## When maintaining legacy preview code

If a module previously tried primitive patterns on JDK 23–27, audit expressions such as `value instanceof int i`, `case double d` labels, or primitive patterns nested inside record patterns.

1. Identify the source type, target type, and conversion rule intended by the legacy branch.
2. If only checking an object's class, replace it with pattern matching using the appropriate wrapper or reference type.
3. If an exact numeric conversion is needed, write range, finiteness, and fractional-part checks before casting; consider `Math.toIntExact` for `long` to `int`.
4. If using `switch` with `float` or `double`, convert the conditions into `if`/`else` branches or map to an enum and then `switch`.
5. Test boundary values, out-of-range values, `NaN`, infinities, and fractional values if those cases belong to the input domain.

Do not assume preview code will continue compiling merely because it ran on JDK 27 with `--enable-preview`. The withdrawal announcement clearly states that JDK 28 will no longer include this feature even with the preview flag enabled.

## Conclusion

Primitive type patterns once aimed to bring primitive types into the same pattern matching model as reference types while using exact numeric conversions to prevent data loss during pattern matching. However, after five previews from JDK 23 to JDK 27, the design team decided to stop development and remove the feature from JDK 28 pending further progress on Java's numeric design. The knowledge to apply today is stable pattern matching for reference types and record patterns, combined with explicit range checks and numeric conversions for primitive data.

## References

- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — confirms JEP 532 as the fifth preview in JDK 27.
- [Oracle Java 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — describes the scope and preview status of primitive patterns syntax in JDK 27.
- [Oracle Java 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — explains lifecycle, enabling flags, and compatibility risks of preview features.
- [Inside Java — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — announcement halting development and removing the feature from JDK 28.
- [OpenJDK Amber mailing list — Withdrawing the Primitive Patterns preview feature](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) — explains reasons related to Project Valhalla's numeric type direction and Constant Patterns plans.
- [Oracle Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — distinguishes finalized pattern matching for `instanceof`, `switch`, and record patterns from preview primitive patterns.
