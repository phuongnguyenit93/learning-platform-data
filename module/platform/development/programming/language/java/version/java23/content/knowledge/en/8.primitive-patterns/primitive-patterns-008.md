# The `when` clause, branch ordering, and dominance

`when` is a guard (guard condition) attached to a pattern in a `case`. A guarded branch is selected only when the value matches the pattern and the `when` expression evaluates to `true`. In a `switch`, labels are evaluated in order from top to bottom; therefore, branch ordering directly affects the result. Java also performs compile-time *dominance* checks to reject branches that can never be selected.

This topic requires distinguishing two parts with different statuses: pattern matching with `switch` and `when` guards for reference types have been stable since Java 21; whereas primitive type patterns introduced in Java 23 remained in preview and were slated for withdrawal in November 2026. Accordingly, the `Integer` examples below are stable syntax you can apply; examples using `case double d` or `case int i` only help you understand the preview history.

## Feature status: what should still be used?

Primitive Types in Patterns, `instanceof`, and `switch` was tested across several releases:

| Release | JEP | Status |
|---|---|---|
| Java 23 | JEP 455 | First preview |
| Java 24 | JEP 488 | Second preview |
| Java 25 | JEP 507 | Third preview |
| Java 26 | JEP 530 | Fourth preview |
| Java 27 | JEP 532 | Fifth preview |

On 11-11-2026, the Java team announced that development of Primitive Types in Patterns, `instanceof`, and `switch` is stopping. The draft JEP for a sixth preview (JEP 8393282) will be withdrawn and the feature will be removed from JDK 28. Therefore, even though JDK 27 provided a fifth preview, you should not build new code on primitive patterns or treat them as stable Java syntax.

`when` was not withdrawn alongside primitive patterns. `when` guards in pattern matching for reference types and pattern `switch` have been an official feature since Java 21 (JEP 441). These parts remain usable on modern JDKs without `--enable-preview`.

| Syntax / capability | Status to understand |
|---|---|
| `case String s when s.isBlank()` | Stable since Java 21 |
| `case Integer n when n > 0` | Stable since Java 21; the pattern here is the reference type `Integer` |
| `case double d when d > 0` | Primitive pattern preview; do not use as a basis for new code |
| `value instanceof int n` | Primitive pattern preview; do not use as a basis for new code |
| `switch (doubleValue)` or `switch (longValue)` | Primitive selector extension belonging to the primitive patterns preview; not a stable `switch` capability |

## How does a `when` guard work?

A guard is a Boolean expression placed immediately after a pattern in a `case` label:

```java
case Pattern variable when booleanExpression -> action;
```

A guarded label matches only when both steps succeed:

1. The selector value matches the pattern and the pattern variable is assigned the value.
2. The `when` expression is evaluated and returns `true`.

If the pattern does not match, the guard is not evaluated. If the pattern matches but the guard returns `false`, Java continues checking the next `case` label. The pattern variable can be used directly inside the guard and in the body of the corresponding branch.

The example below uses reference-type patterns and is therefore stable code:

```java
static String classify(Object value) {
    return switch (value) {
        case null -> "missing";
        case Integer n when n < 0 -> "negative integer";
        case Integer n when n == 0 -> "zero";
        case Integer n -> "positive integer";
        case String s when s.isBlank() -> "blank text";
        case String s -> "text";
        default -> "other";
    };
}
```

For an `Integer`, Java evaluates the two guards in order. If `n < 0` is false, Java tries the `n == 0` guard; if both are false, the unguarded `Integer n` pattern catches the remaining integers. For `String`, blank strings are handled before the general branch covering all strings.

### Rules for guard expressions

- A guard must have type `boolean` or `Boolean`.
- Pattern variables declared in the `case` label are in scope inside that guard.
- Local variables, parameters, or exception parameters used in a guard must be `final` or *effectively final* unless declared inside the guard itself.
- A guard must not be a constant expression with value `false`.
- A `when true` guard is treated as an unguarded label for dominance-checking purposes.

Keep guards short, readable, and free of side effects. A guard may be skipped when a pattern does not match, or evaluated before a later branch if the current branch precedes it; therefore, do not put data writes, counter increments, or state mutations inside a guard.

## Branch evaluation order

Java evaluates `case` labels in the order they appear in `switch`. The first label that matches both the pattern and its guard is selected. With `->` syntax, only that branch executes; control does not fall through to the next branch.

A readable and error-resistant order is:

1. `case null` if the selector can be `null`.
2. Constants or specific cases.
3. Guarded patterns, from narrowest to broadest conditions.
4. Unguarded general patterns.
5. `default` at the end if a fallback branch is still needed.

Example with `Integer`:

```java
static String describe(Integer value) {
    return switch (value) {
        case null -> "missing";
        case 0 -> "zero";
        case Integer n when n > 0 -> "positive";
        case Integer n -> "negative";
    };
}
```

The branches sequentially cover `null`, zero, positive numbers, and the remaining integers. The final branch is an unguarded pattern that receives any `Integer` values not handled by earlier branches.

### Why should constants precede guards?

Guards generally cannot be proven always true or always false by the compiler. As a result, a guarded pattern usually does not dominate a subsequent constant label. However, that does not mean the constant branch will run first.

```java
static String example(Integer value) {
    return switch (value) {
        case Integer n when n > 0 -> "positive";
        case 1 -> "exactly one";
        case Integer n -> "zero or negative";
        case null -> "missing";
    };
}
```

The snippet above may pass dominance checking for `case 1`, yet when `value` equals `1`, the guard `n > 0` is true and the first branch is chosen. The `case 1` branch therefore never executes for `1`. Rewrite it in specific-first, general-last order:

```java
static String betterExample(Integer value) {
    return switch (value) {
        case null -> "missing";
        case 1 -> "exactly one";
        case Integer n when n > 0 -> "positive";
        case Integer n -> "zero or negative";
    };
}
```

Branch ordering is thus part of program logic, not merely formatting for readability.

## What is dominance?

A `case` label is *dominated* when every value that could match that label already matches a preceding label. Java reports a compile-time error because the later branch can never be chosen on any execution.

Dominance is a static compiler rule. It differs from a guard returning `false`: the compiler cannot always deduce the value of an arbitrary Boolean expression, so some guarded labels remain structurally valid even when the ordering makes a specific branch unlikely or impossible to reach.

### General pattern before a specific pattern

```java
static void printValue(Object value) {
    switch (value) {
        case CharSequence text -> System.out.println("sequence: " + text);
        case String text -> System.out.println("string: " + text); // Compile-time error
        default -> System.out.println("other");
    }
}
```

`String` is a subtype of `CharSequence`. Every `String` object matches the earlier `CharSequence` branch, so the `String` branch is dominated. Reorder to handle the specific type first:

```java
static void printValue(Object value) {
    switch (value) {
        case String text -> System.out.println("string: " + text);
        case CharSequence text -> System.out.println("sequence: " + text);
        default -> System.out.println("other");
    }
}
```

### Unguarded pattern before a guarded pattern of the same type

```java
switch (text) {
    case String s -> System.out.println("any string");
    case String s when s.isBlank() -> System.out.println("blank string"); // Error
}
```

The unguarded pattern `String s` receives all strings. The later branch has no strings left to handle and is flagged as dominated by the compiler. Put the narrower case first:

```java
switch (text) {
    case String s when s.isBlank() -> System.out.println("blank string");
    case String s -> System.out.println("non-blank string");
    case null -> System.out.println("missing");
}
```

A guarded pattern is not considered to dominate an unguarded pattern of the same type, because the compiler cannot prove the guard holds for all values. The reverse does not hold: an earlier unguarded pattern dominates a later guarded pattern of the same type.

### A pattern can dominate a constant label

```java
switch (value) {
    case Integer n -> System.out.println("integer: " + n);
    case 1 -> System.out.println("one"); // Compile-time error
}
```

If the selector has type `Integer`, the unguarded pattern `Integer n` matches every non-`null` `Integer` value, including `1`. Thus, the later `case 1` is dominated. Place constant branches before general patterns.

## `default`, `null`, and catch-all branches

- `default` handles values that do not match other labels, but does not automatically handle a `null` selector in a `switch` with a reference-type selector.
- If the selector can be `null`, add `case null` or explicitly check for null before `switch`.
- In a `switch` with pattern labels, do not place `default` before pattern labels or `null` labels; keeping `default` at the end keeps ordering clear and avoids compile errors.
- An unguarded pattern may be unconditional for the selector type and match every non-`null` value of that type. In that case, subsequent labels can be dominated, including `default`.

Example:

```java
static String safeName(Object value) {
    return switch (value) {
        case null -> "(no value)";
        case String s when !s.isBlank() -> s;
        case String s -> "(blank)";
        default -> "(not text)";
    };
}
```

If `case null` is omitted, a `switch` receiving a `null` selector throws `NullPointerException`; `default` does not substitute for `case null`.

## Primitive patterns: why Java 23 examples are no longer the path forward

The first Java 23 preview allowed writing primitive type patterns in pattern contexts and extended `instanceof` and `switch` to `boolean`, `long`, `float`, `double`, and other primitive types. Subsequent previews further adjusted conversion and dominance rules. The example below illustrates syntax that appeared in preview documentation, not recommended code:

```java
// Historical example: primitive pattern preview, do not use for new code.
static String oldPreviewRating(double rating) {
    return switch (rating) {
        case 0d -> "0 stars";
        case double d when d > 0d && d < 2.5d -> "not good";
        case double d when d >= 2.5d && d < 5d -> "better";
        case 5d -> "5 stars";
        default -> "invalid";
    };
}
```

In the preview, `case double d` is a top-level primitive pattern and the guard restricts the range of variable `d`. This syntax did not become stable Java syntax. JDK 27 documentation records it as the fifth preview; the subsequent decision to stop development means code relying on this feature should be replaced before moving to JDK 28.

### Why is dominance for primitive patterns complex?

For reference types, dominance is usually based on supertype–subtype relationships. For primitive patterns, the compiler also had to consider whether converting between primitive types preserves values. For example, in the JDK 26/27 preview specification: if a `switch` receives a `float`, a `case int i` branch does not match every `float` value; however, every value matching `byte` can convert exactly to `int`. Consequently, a preceding `case int i` can dominate a subsequent `case byte b`.

```java
// Illustrates rules in the primitive-pattern preview only.
float value = 100.01f;
switch (value) {
    case int i -> System.out.println("as int: " + i);
    case byte b -> System.out.println("as byte: " + b); // Dominated in preview
    default -> System.out.println("as float: " + value);
}
```

Another example in the preview is that a `float` pattern can dominate a constant label `100` when converting the constant value from `int` to `float` is exact. These rules explain why dominance checking for primitive patterns is more complex than subtype checking. Because the feature has been withdrawn, do not memorize these preview cases as a language contract for future JDKs.

## Stable alternatives for primitive values

If you need to classify a `double`, use `if`/`else` with explicit conditions. This approach works on modern JDKs without relying on the primitive-pattern preview:

```java
static String rating(double value) {
    if (Double.isNaN(value) || value < 0d || value > 5d) {
        return "invalid";
    }
    if (value == 0d) {
        return "0 stars";
    }
    if (value < 2.5d) {
        return "not good";
    }
    if (value < 5d) {
        return "better";
    }
    return "5 stars";
}
```

For data already boxed into `Integer`, you can use stable pattern `switch` with `when`, as in earlier examples. For `int`, `byte`, `short`, or `char`, traditional `switch` with constant labels remains the stable choice. Pick the construct based on the actual data type and condition clarity.

## Checklist when designing a guarded `switch`

1. Determine whether the selector is a reference type or primitive; do not confuse stable wrapper patterns with preview primitive patterns.
2. Handle `null` explicitly if the selector is a reference type.
3. Place constants and specific cases before general branches.
4. Place guarded patterns before unguarded patterns of the same type.
5. Do not place a supertype pattern before a subtype pattern if the subtype branch needs to run.
6. Read a guard as a pure Boolean condition; if the guard is false, Java continues checking the next branch.
7. Place `default` last and inspect compiler diagnostics for dominance.
8. Do not put primitive patterns into production code: this feature remained preview-only in JDK 27 and has been announced for discontinuation and removal from JDK 28.

## Compiling and running

Examples using pattern `switch` with reference types and `when` guards can be compiled on Java 21 and later without enabling preview:

```bash
javac --release 21 PatternSwitchDemo.java
java PatternSwitchDemo
```

Do not use `--enable-preview` to introduce primitive patterns into new projects. Preview flags are only for testing compatibility with a specific JDK release; they do not turn preview features into stable APIs and do not guarantee code will keep compiling on the next JDK.

## References

- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — pattern switch finalized in Java 21.
- [Java SE 27 Language Guide: Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html) — `when` guards, branch evaluation order, dominance, `null`, and `default`.
- [Java SE 21 Language Changes: JEP 441](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html) — confirms pattern switch is a permanent feature as of Java 21.
- [JEP 455](https://openjdk.org/jeps/455), [JEP 488](https://openjdk.org/jeps/488), [JEP 507](https://openjdk.org/jeps/507), [JEP 530](https://openjdk.org/jeps/530), [JEP 532](https://openjdk.org/jeps/532) — primitive patterns preview history from Java 23 to Java 27.
- [JLS Java SE 27 — Primitive Types in Patterns, Fifth Preview](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — preview rules on guards, dominance, and exact conversions; reference only for understanding legacy code.
- [Inside Java: Withdrawing the Primitive Patterns Preview Feature (2026-11-11)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — announcement stopping development and planning removal from JDK 28.
