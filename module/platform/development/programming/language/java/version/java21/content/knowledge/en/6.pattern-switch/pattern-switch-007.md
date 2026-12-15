# Evaluation Order of Patterns and Guards

In Java 21, pattern matching for `switch` allows a branch to check a type, a record structure, and additional conditions. When multiple branches could apply to the same value, declaration order and guard outcomes determine which branch is selected.

Understanding evaluation order helps prevent general branches from shadowing specific branches, clarifies when guards run, and accurately predicts behavior when a pattern or guard does not match. The content below uses syntax finalized in Java 21 (JEP 441), without requiring Preview to be enabled.

## 1. General sequence of a pattern switch

For a switch expression or switch statement using arrow rules (`case ... ->`), the sequence can be understood as follows:

1. Java evaluates the selector expression exactly once to obtain the value to classify.
2. If the value is `null`, Java processes the `case null` label according to its dedicated rules. If this label is absent, the switch throws `NullPointerException`, even when `default` is present.
3. For a non-null value, `case` labels are evaluated in the order they appear in the switch block.
4. For a label with a pattern, Java checks whether the value matches the pattern. If it does not match, evaluation moves to the next label.
5. If the pattern matches and the label has a `when` guard, Java evaluates the guard. If the guard returns `true`, the branch is selected; if it returns `false`, evaluation continues with the next label.
6. Once a matching label is found, Java executes that branch. With arrow rules, the switch does not automatically fall through to the next branch.

This is the runtime evaluation order. The compiler also checks rules such as dominance to detect certain labels that definitely can never be selected.

## 2. The selector is evaluated once

The expression placed inside `switch (...)` is evaluated once before checking the labels. Moving from one label to the next does not re-evaluate the selector expression.

```java
static Object readNextValue() {
    System.out.println("read selector");
    return "Java 21";
}

static String describeNextValue() {
    return switch (readNextValue()) {
        case String text -> "text: " + text;
        case Integer number -> "number: " + number;
        default -> "other";
    };
}
```

When `describeNextValue()` is called, the line `read selector` is printed only once. Therefore, avoid placing an expression with unpredictable side effects inside the selector; if needed, compute the value beforehand and pass the variable into `switch`.

## 3. Labels are evaluated from top to bottom

Once a value matches a label, subsequent labels are no longer evaluated. Therefore, place specific branches before general branches.

```java
static String classify(Object value) {
    return switch (value) {
        case String text -> "text";
        case Integer number -> "integer";
        default -> "other";
    };
}
```

For example, if `case Object object` is placed before `case String text`, the `Object` branch covers all non-null values and the subsequent `String` label is rejected by the compiler because it is dominated by the earlier label.

```java
// Invalid: case Object covers every non-null String.
static String invalidOrder(Object value) {
    return switch (value) {
        case null -> "null";
        case Object object -> "object";
        // case String text -> "text"; // dominated
    };
}
```

Ordering also matters among types within the same hierarchy. With `Number` and `Integer`, place `Integer` before `Number` so integer values are handled by the specialized branch.

```java
static String describeNumber(Number value) {
    return switch (value) {
        case null -> "null";
        case Integer number -> "integer: " + number;
        case Number number -> "number: " + number;
    };
}
```

The example above handles `null` with `case null`. The `Number` branch acts as the general branch for remaining `Number` values after `Integer` has been checked.

## 4. A `when` guard is evaluated only after the pattern matches

A guard is a boolean expression placed after a pattern using the `when` keyword. Java evaluates the guard only when the value has matched that label's pattern. If the guard returns `false`, the switch continues evaluating the next label.

```java
static String classifyText(String text) {
    return switch (text) {
        case null -> "null";
        case String value when value.isBlank() -> "blank";
        case String value when value.length() < 8 -> "short";
        case String value -> "long";
    };
}
```

For an empty or whitespace-only string, the `blank` branch is selected. For a non-blank string with fewer than 8 characters, the first guard is false, the second guard is true, and the `short` branch is selected. Remaining strings reach the `long` branch.

The order of two guarded branches changes the outcome. If the `length() < 8` branch is placed before the `isBlank()` branch, a short blank string is also classified as `short`; the subsequent `blank` branch will never be selected for that value.

A guard can use the pattern variable created by the pattern. For example, `value` in `case String value when value.length() < 8` has type `String` and is scoped only to the corresponding label/branch.

## 5. A false guard continues the switch; a throwing guard propagates the error

A guard returning `false` does not terminate the switch. Java continues evaluating subsequent labels in source order. Conversely, if evaluating a guard throws an exception, that exception propagates outward; the switch does not treat an exception as a `false` result to try the next branch.

```java
static boolean isApproved(String value) {
    return value.startsWith("approved:");
}

static String route(Object input) {
    return switch (input) {
        case String value when isApproved(value) -> "approved";
        case String value -> "unapproved text";
        default -> "not text";
    };
}
```

For a string starting with `approved:`, the guard returns `true` and the first branch is selected. For other strings, the guard returns `false`, and then the second `String` branch handles the value. Non-string values go to `default`.

Standard boolean operators can be used in guards. For example, `when value != null && value.length() > 5` evaluates the left-hand side first; if it is false, the right-hand side is not evaluated due to short-circuiting of `&&`. However, with the pattern `String value`, the pattern itself does not match `null`, so checking `value != null` is usually redundant.

## 6. Dominance rules are checked at compile time

Dominance is the compiler rule used to detect a later label that can never be selected because an earlier label already covers every value the later label could match. This is a structural error detected at compile time, distinct from a guard happening to return `true` on a given run.

- An unguarded pattern can dominate a compatible narrower pattern appearing later. For example, `case String s` dominates a subsequent `case String s when ...`.
- Specific patterns should be placed before general patterns. For example, `case Integer i` before `case Number n`.
- A guard that is not a constant expression `true` can return `false`, so a guarded pattern typically does not dominate a broader pattern after it.
- A guard that is a constant expression with value `true` can cause that pattern to dominate compatible patterns after it.

Valid example: the guarded branch tests the condition first, and the unguarded branch handles the rest:

```java
static String check(Object value) {
    return switch (value) {
        case String text when text.isBlank() -> "blank";
        case String text -> "non-blank text";
        default -> "other";
    };
}
```

Invalid example: the unguarded branch already accepts every `String`, so the subsequent guarded branch can never be selected:

```java
// Invalid because the first String label dominates the second label.
static String invalidGuardOrder(Object value) {
    return switch (value) {
        case String text -> "text";
        // case String text when text.isBlank() -> "blank";
        default -> "other";
    };
}
```

The compiler also checks exhaustiveness of switch expressions. With a sealed hierarchy or enum, branches can cover the entire input type without needing `default`. Do not mechanically add `default` if you want the compiler to help detect new subtypes added later.

## 7. Record patterns check components in order

When a record pattern has multiple component patterns, Java checks components from left to right. If a component fails to match, that record pattern fails and later components do not need to be checked. A label's guard is evaluated only after the entire record pattern matches.

```java
record Pair(Object first, Object second) {}

static String describePair(Object input) {
    return switch (input) {
        case Pair(String first, String second)
                when !first.isBlank() && !second.isBlank() -> "two non-blank strings";
        case Pair(String first, String second) -> "two strings";
        case Pair pair -> "other pair";
        default -> "not a pair";
    };
}
```

Java first determines whether the value is a `Pair`, then checks the `first` and `second` components in order. Only if both components are `String` does the guard run. If the guard is false, the next `Pair(String first, String second)` label can accept the same value and return `two strings`.

Do not rely on side effects in record accessors or guards to drive business logic. Record accessors should return components reliably; guards should be easy-to-understand checks with minimal side effects. This keeps evaluation order clear and avoids unpredictable behavior while patterns are tested.

## 8. Null handling is a dedicated rule of switch

Reference-type patterns such as `String text` do not match `null`. In Java 21, a `null` selector causes a switch to throw `NullPointerException` if the switch block lacks a `case null` label. A standalone `default` does not accept null.

```java
static String safeDescribe(Object value) {
    return switch (value) {
        case null -> "null value";
        case String text -> "text";
        default -> "other";
    };
}
```

You can write `case null, default -> ...` when the same branch needs to handle both null and any value not accepted by other branches. If you need to distinguish null from remaining values, use two separate branches as in the example above.

## 9. How to design pattern and guard ordering

When constructing a pattern switch, you can apply the following design sequence:

1. Handle `null` explicitly if the selector can be null.
2. Place special values or types before general types, such as constant labels before a `String` pattern, or `Integer` before `Number`.
3. For the same type, place specific guarded patterns before broader guarded patterns.
4. Place an unguarded pattern as a fallback branch after the necessary guards.
5. Check compiler diagnostics for dominance and exhaustiveness; do not work around them by arbitrarily reordering branches.
6. Keep guards short, readable, and free of side effects. If a condition is complex, extract it into a method whose name clearly describes its meaning.

| Goal | Suggested order |
|---|---|
| Classify blank strings before all strings | `String` with `isBlank()` guard → unguarded `String` |
| Classify integers separately before all numbers | `Integer` → `Number` |
| Classify subtypes of a sealed hierarchy | Specific subtypes → general branch if needed |
| Handle null | `case null` → other patterns → `default` |

## 10. Compiling with Java 21

Pattern Matching for `switch` was finalized in Java 21 via JEP 441. Guards use the `when` keyword; Preview does not need to be enabled to compile the examples in this lesson.

```bash
javac --release 21 -d out src/PatternSwitchOrderDemo.java
java -cp out PatternSwitchOrderDemo
```

Ensure both compiler and runtime match Java 21. With Maven or Gradle, set the compiler release/toolchain to 21 and do not pass `--enable-preview` for these finalized features.

## 11. References

- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [Java Language Specification, Java SE 21 — Switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28)
- [Java Language Specification, Java SE 21 — Switch Statements](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11)
- [Java Language Specification, Java SE 21 — Patterns](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.30)
- [Oracle — Pattern Matching for switch](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
