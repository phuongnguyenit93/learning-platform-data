# Impact of guards when checking dominance and type coverage

In Java 21, pattern matching for `switch` allows adding a guard with the `when` keyword so that a branch is selected only when the pattern matches and an additional condition holds. Guards affect two important static compiler checks: **dominance** (whether one label shadows a subsequent label) and **type coverage** (whether the labels cover the entire input type).

The core point is that the compiler cannot assume an ordinary guard will return `true`. Because a guard can evaluate to `false` at runtime, such a guarded pattern is not considered to cover the entire type recognized by the pattern. The exception is a guard whose value is the constant expression `true` under Java's rules.

## 1. Guards are checked after the pattern matches

Structure of a guarded case in Java 21:

```java
case String text when text.isBlank() -> "blank";
```

Java first checks whether the value is a `String`. Only when the pattern matches is the guard `text.isBlank()` evaluated. If the guard returns `true`, the branch is selected; if it returns `false`, the `switch` continues checking subsequent labels.

```java
static String classify(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "blank";
        case String text -> "non-blank text";
        default -> "other";
    };
}
```

For a blank string, the first branch is selected. For a non-blank string, the first pattern matches but the guard is false; the second `String` label then handles the value. This is why placing a guarded label before an unguarded label of the same type can be valid.

## 2. Guards and dominance rules

Dominance is a compile-time check to detect when a later `case` label is guaranteed never to be selected because an earlier label already covers every value it could receive.

For compatible patterns, an earlier pattern label can dominate a later label when the earlier pattern covers the later pattern and the earlier label has no guard, or its guard is a constant expression with value `true`.

For example, an unguarded `String` pattern covers every `String` value, so a guarded label of the same type after it is dominated:

```java
// Invalid: the first String label dominates the second label.
static String invalidOrder(Object value) {
    return switch (value) {
        case String text -> "text";
        // case String text when text.isBlank() -> "blank";
        default -> "other";
    };
}
```

Reversing the order is valid because the first guard can evaluate to false. Then the subsequent unguarded `String` label receives the remaining values:

```java
static String validOrder(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "blank";
        case String text -> "text";
        default -> "other";
    };
}
```

A guard that is not the constant expression `true` does not cause an earlier label to dominate a compatible broader pattern after it. The compiler does not execute guards to prove conditions true or false; it relies on the language's static rules.

## 3. Constant `true` guards are treated as unconstrained patterns

Java can determine the value of a constant expression at compile time. If a guard is a constant expression with value `true`, the guard excludes no values that the pattern can accept. Therefore, in dominance and type coverage checks, that label is treated like an unguarded pattern.

```java
// Invalid: guard true does not restrict the String pattern.
static String constantTrueGuard(Object value) {
    return switch (value) {
        case String text when true -> "text";
        // case String text -> "another text"; // dominated
        default -> "other";
    };
}
```

Conversely, a method call—even one that always returns `true` in practice—is not a constant expression under Java's definition:

```java
static boolean alwaysTrue() {
    return true;
}

static String methodGuard(Object value) {
    return switch (value) {
        case String text when alwaysTrue() -> "text";
        case String text -> "remaining text";
        default -> "other";
    };
}
```

The compiler does not execute `alwaysTrue()` to analyze dominance. Because the guard is a method call, it could return `false` or throw an exception during execution; thus the second `String` label can still be selected and is not dominated.

## 4. Guards and type coverage

Type coverage is how the compiler determines which types are covered by the labels in a `switch`. It is used to check exhaustiveness, especially for switch expressions and switch statements that use pattern labels.

A pattern with a guard contributes to type coverage only when there is no guard or the guard is a constant expression with value `true`. An ordinary guard does not contribute type coverage because it can return `false`, leaving part of the values of that type unhandled.

Example with a sealed hierarchy:

```java
sealed interface Shape permits Circle, Rectangle {}
record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

static String describe(Shape shape) {
    return switch (shape) {
        case Circle circle when circle.radius() > 0 -> "positive circle";
        case Rectangle rectangle -> "rectangle";
    };
}
```

The switch expression above is not exhaustive. A `Circle` can have a radius not greater than 0, making the guard return `false`; no other label handles those `Circle` values. The guarded `Circle` label does not contribute type coverage for the entire `Circle` type.

Add an unguarded `Circle` label to handle the remainder:

```java
static String describeCompletely(Shape shape) {
    return switch (shape) {
        case Circle circle when circle.radius() > 0 -> "positive circle";
        case Circle circle -> "circle with non-positive radius";
        case Rectangle rectangle -> "rectangle";
    };
}
```

Now every `Circle` is handled: if the guard is true, the first branch runs; if the guard is false, the subsequent unguarded `Circle` branch receives the value. `Rectangle` is handled in the last branch, so the `switch` has complete type coverage for the sealed hierarchy `Shape`.

## 5. Constant `true` guards can contribute type coverage

Because a constant `true` guard excludes no values, such a pattern can contribute type coverage like an unguarded pattern. For example, `case Circle c when true` covers the entire `Circle` type under static checking.

```java
static String describeWithConstantGuard(Shape shape) {
    return switch (shape) {
        case Circle circle when true -> "circle";
        case Rectangle rectangle -> "rectangle";
    };
}
```

This example is exhaustive with respect to the subtypes declared in `Shape`. However, `when true` provides no useful filtering condition; in application code, omit the guard unless there is a clear reason to keep it.

## 6. Record patterns must also cover all components

Type coverage does not depend solely on guards. A record pattern covers an entire record type only when all of its component patterns are total patterns for their corresponding component types.

For example, `Pair` has two components of type `Object`. The pattern `Pair(String left, String right)` matches only when both components are strings, so it does not cover every instance of `Pair`:

```java
sealed interface Payload permits Pair, Text {}
record Pair(Object left, Object right) implements Payload {}
record Text(String value) implements Payload {}

static String read(Payload payload) {
    return switch (payload) {
        case Pair(String left, String right) -> "pair of strings";
        case Text(var value) -> value;
    };
}
```

This `switch` is not exhaustive: a `Pair` with an `Integer`, `null`, or other component type still does not match the first branch. The `Text(var value)` branch is total for `Text` because `var` accepts every component value of its declared type.

Change to a total record pattern to cover every `Pair`:

```java
static String readCompletely(Payload payload) {
    return switch (payload) {
        case Pair(var left, var right) -> "pair";
        case Text(var value) -> value;
    };
}
```

The `var` component patterns are both total, so the record pattern covers every instance of `Pair`. Combined with the `Text` branch, the `switch` has full type coverage for `Payload`.

## 7. Distinguishing type coverage from null handling

`case null` handles the `null` value via a separate label; it does not contribute type coverage for a reference type. `default` serves as a branch covering remaining types, but under Java 21 rules, `default` alone does not accept a `null` selector.

```java
static String describeNullable(Object value) {
    return switch (value) {
        case null -> "null";
        case String text when text.isBlank() -> "blank text";
        case String text -> "text";
        default -> "other";
    };
}
```

In this example, `case null` handles `null`. The two `String` labels handle all string values: the first guard filters blank strings, and the second label receives the remainder. `default` handles other types.

When a selector can be `null` and the application needs explicit behavior, declare `case null` or combine it with `default` via `case null, default`. Do not infer that a `switch` that is type-exhaustive automatically handles `null`.

## 8. Summary table of rules

| Case label | Can it dominate a compatible later pattern? | Contributes type coverage? |
|---|---|---|
| Unguarded pattern | Yes, if the earlier pattern covers the later pattern | Yes, for the type portion covered by the pattern |
| Pattern with an ordinary guard | Not based on that guard to dominate a later label | No |
| Pattern with a constant `true` guard | Yes, like an unguarded pattern | Yes, like an unguarded pattern |
| Pattern with a constant `false` guard | No | No |
| `case null` | Does not dominate type-based patterns | No; handles `null` separately |
| `default` | Serves as the catch-all label for remaining cases per switch rules | Covers the remaining type coverage |

For record patterns, type coverage also depends on whether the component patterns are total for their component types. Therefore, you cannot simply look at the record name in a label and conclude that the entire record type is covered.

## 9. How to design a switch with guards

When writing a switch expression or switch statement that uses pattern labels, follow these steps:

1. List the input types that can occur; for a sealed hierarchy, inspect all permitted subtypes.
2. Place specific patterns before general patterns to avoid unintended dominance.
3. Place filtering guards before an unguarded pattern of the same type; keep the unguarded branch to catch values rejected by the guard if needed.
4. Check type coverage: every subtype needs an unguarded branch, a constant `true` guard, or a total pattern covering it.
5. For record patterns, check component patterns as well; an overly narrow component pattern can make the record pattern non-total.
6. Handle `null` explicitly if the selector can be `null`.
7. Use compiler diagnostics to verify dominance and exhaustiveness after finalizing the labels.

Do not use a guard that happens to be always true for current data as a substitute for a covering branch. The compiler treats a guard as constant `true` only when it is a constant expression according to Java's rules; runtime observations do not alter type coverage.

## 10. Compiling with Java 21

Pattern Matching for `switch` was finalized in Java 21 via JEP 441. Guards use the `when` keyword; the examples in this article do not require enabling Preview.

```bash
javac --release 21 -d out src/SwitchCoverageDemo.java
java -cp out SwitchCoverageDemo
```

Set the compiler release or toolchain to Java 21 so the compiler enforces the rules of this version accurately. Do not pass `--enable-preview` for pattern switches that are already final in Java 21.

## 11. References

- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [Java Language Specification, Java SE 21 — Switch Statements](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11)
- [Java Language Specification, Java SE 21 — Switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28)
- [Java Language Specification, Java SE 21 — Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30)
- [Oracle — Pattern Matching for switch](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
