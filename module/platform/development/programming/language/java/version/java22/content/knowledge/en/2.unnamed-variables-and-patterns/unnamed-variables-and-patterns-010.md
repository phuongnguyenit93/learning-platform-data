# Exhaustiveness, Branch Ordering, and Null Handling When Combining Unnamed Patterns with switch

Unnamed Variables & Patterns was standardized in Java 22 via JEP 456. When combined with pattern matching for `switch`, which has been official since Java 21, this feature lets you write concise handling branches while clearly showing which data types or components must be checked and which components are ignored.

To use it correctly, you must distinguish three issues: **exhaustiveness** determines whether the switch handles all required cases; **branch ordering** decides which branch is selected when multiple patterns can match; and **null** has its own rules and is not automatically handled by `default`.

## 1. Two Ways of Using the Underscore in Patterns

In the Java language, `_` is a reserved keyword. It does not create a variable that can be referenced inside the branch body.

There are two usages to distinguish:

| Syntax | Meaning |
|---|---|
| `case String _` | A type pattern checking that the value is a `String`, while declaring an **unnamed pattern variable** because the variable is not needed. |
| `case Point(int x, _)` | A record pattern extracting component `x` and using an **unnamed pattern** `_` to ignore the remaining component. |

The first example is not a standalone unnamed pattern: `_` replaces the variable name inside a type pattern. The unnamed pattern `_` only appears in component positions of a record pattern. Therefore, you cannot write `case _ -> ...` as a catch-all branch; use `default` or a pattern with an appropriate type.

```java
record Point(int x, int y) {}

static String describe(Object value) {
    return switch (value) {
        case Point(int x, _) -> "Point with x-coordinate " + x;
        case String _ -> "A string";
        case null -> "No value";
        default -> "Other data type";
    };
}
```

Here, `Point(int x, _)` only matches a `Point` object; `x` is bound into a variable for use, while `y` is unnamed. `String _` checks the value's type without creating a string variable to use in the branch.

## 2. Exhaustiveness of switch

A switch is considered exhaustive when its `case` labels cover all cases that the type of the selector expression can provide. This is an important requirement of `switch` expressions and of enhanced `switch` statements containing patterns or a `null` label.

Common ways to achieve exhaustiveness:

- Use `default` to handle values that do not match specific branches.
- List all enum constants when the selector is an enum type.
- For a sealed class or sealed interface, handle every permitted subtype with a corresponding pattern.
- For a record, use a record pattern whose component patterns cover the type of each component. `_` is a useful choice when that component does not need to be read.

Sealed hierarchy example:

```java
sealed interface PaymentResult permits Approved, Rejected {}

record Approved(String transactionId, long amount) implements PaymentResult {}
record Rejected(String code, String reason) implements PaymentResult {}

static String message(PaymentResult result) {
    return switch (result) {
        case Approved(String transactionId, _) -> "Approved: " + transactionId;
        case Rejected(String code, _) -> "Rejected: " + code;
        case null -> "No result yet";
    };
}
```

`PaymentResult` only permits two subtypes: `Approved` and `Rejected`. The two record patterns cover those two types; `_` ignores `amount` and `reason`. The `null` branch handles the case where the selector references no object. Because both permitted subtypes and the null branch are listed, the switch expression does not need `default`.

For an open type like `Object`, `default` is usually needed to handle unlisted types:

```java
static String classify(Object value) {
    return switch (value) {
        case null -> "null";
        case String _ -> "string";
        case Number _ -> "number";
        default -> "other type";
    };
}
```

Note that compile-time exhaustiveness and null handling are two separate questions. A `default` branch can make a switch exhaustive with respect to data types, yet it is not selected when the selector is `null`.

## 3. Branch Ordering and Dominance Rules

When the selector is non-null, Java evaluates `case` labels in order of appearance and selects the first label whose pattern matches and whose `when` guard (if any) is satisfied. Therefore, branch order directly affects the result.

The compiler also checks **pattern dominance** (an earlier pattern dominating a later pattern). If every value matching a later pattern would already match an earlier unguarded pattern, the later branch is unreachable and the program fails to compile.

### Place Specific Types Before General Types

`String` is a subtype of `CharSequence`. If `CharSequence _` is placed before `String _`, every string is already handled by the first branch, making the `String` branch unreachable:

```java
// Does not compile: CharSequence dominates String.
static String invalidOrder(Object value) {
    return switch (value) {
        case CharSequence _ -> "character sequence";
        case String _ -> "String"; // Dominated
        default -> "other";
    };
}
```

The valid order places the specific type first:

```java
static String validOrder(Object value) {
    return switch (value) {
        case String _ -> "String";
        case CharSequence _ -> "other character sequence";
        case null -> "null";
        default -> "other";
    };
}
```

The `String` branch catches all strings first; the `CharSequence` branch receives objects implementing this interface that are not `String`.

### Place Specific Constants Before Covering Type Patterns

An unguarded type pattern can also dominate a constant branch appearing after it. For instance, `Integer _` covers the value `0`, so the following order is invalid:

```java
// Does not compile: Integer _ dominates constant 0.
static String invalidNumberOrder(Integer value) {
    return switch (value) {
        case Integer _ -> "integer";
        case 0 -> "zero"; // Dominated
        case null -> "null";
    };
}
```

Place the specific constant before the general pattern:

```java
static String numberLabel(Integer value) {
    return switch (value) {
        case null -> "null";
        case 0 -> "zero";
        case Integer _ -> "non-zero integer";
    };
}
```

### Use Guards to Split a Type into Multiple Cases

A `when` clause adds a condition to a pattern. If the pattern matches but the guard evaluates to `false`, Java continues checking subsequent branches. Therefore, you can place narrower cases first and use an unnamed pattern as the general fallback branch:

```java
static String describeText(String value) {
    return switch (value) {
        case null -> "null";
        case String text when text.isBlank() -> "empty or whitespace-only string";
        case String _ -> "string with content";
    };
}
```

The first branch catches empty or whitespace-only strings. If `String` matches but the guard is false, the subsequent `String _` branch catches the remaining strings. If `String _` were placed first, the guarded branch after it would be dominated because the general branch already covers every `String`.

A guard that is the constant `true` is treated like an unguarded pattern when checking dominance. For data-dependent guards such as `text.isBlank()`, the compiler cannot prove in advance which values the guard will accept; therefore, you must order branches so specific cases come first.

## 4. `default` Does Not Handle a Null Selector

This is the most error-prone rule when writing pattern switches. If the selector is `null`, Java looks for a `case null` label. If no such label exists, the switch throws `NullPointerException`, even when `default` is present.

```java
static String unsafe(Object value) {
    return switch (value) {
        case String _ -> "string";
        default -> "other type";
    };
}
```

`unsafe(null)` throws `NullPointerException`. `default` only receives non-null values that do not match any preceding label.

To handle null explicitly, add `case null`:

```java
static String safe(Object value) {
    return switch (value) {
        case null -> "no value";
        case String _ -> "string";
        default -> "other type";
    };
}
```

If null and all remaining values share the same handling, you can use the combined label `case null, default`:

```java
static String fallback(Object value) {
    return switch (value) {
        case String _ -> "string";
        case null, default -> "not a string or null";
    };
}
```

The `case null, default` label matches every value, including null, and must be placed at the end of the switch. Do not place any additional branches after this combined label.

## 5. Null Inside Record Patterns

It is important to distinguish a null selector from a record component whose value is null:

- A **top-level record pattern** does not match when the selector object itself is null. To handle that case, `case null` or `case null, default` is needed.
- An unnamed pattern `_` in a record component list matches any value of the corresponding component, including null.

Example:

```java
record Envelope(String payload) {}

static String inspect(Envelope envelope) {
    return switch (envelope) {
        case null -> "no envelope";
        case Envelope(_) -> "has envelope";
    };
}
```

`new Envelope(null)` matches `Envelope(_)`, because the `Envelope` object exists and `_` accepts the null `payload` component. However, if `envelope` itself is null, the record pattern does not match and the `case null` branch is selected.

This distinction is useful when a component is simply irrelevant to the current processing. If you need to distinguish null from other values, do not ignore the component with `_`; name it or use an appropriate pattern to check it.

## 6. Practical Branch Ordering Checklist

For pattern switches using arrow rules (`->`), the following order can be applied:

1. Place `case null` early if null has distinct behavior.
2. Place specific constants before type patterns that could cover them.
3. Place subtype patterns before supertype or general interface patterns.
4. Place patterns with `when` guards before unguarded patterns of the same type scope.
5. Place general patterns and `default` at the end; if using `case null, default`, this label must be the last label.

Arrow rules do not automatically fall through to the next branch like traditional `case ...:` syntax. Each arrow branch terminates independently, helping avoid fall-through bugs and making selection order easier to read.

## 7. Checking Exhaustiveness When Designing Switch Expressions

When writing a switch expression, verify the following questions:

| Question | How to Verify |
|---|---|
| Are all subtypes of a sealed type covered? | List all permitted direct subclasses/subinterfaces or add `default`. |
| Does the record pattern cover all components? | Check each component; use `_` if a component does not need to be used. |
| Does a general pattern appear before a specific pattern? | Check subtype relationships and unguarded patterns to avoid dominance. |
| If a guard is false, which branch handles the value next? | Place a general pattern after the guard to receive remaining values. |
| How is a null selector handled? | Add `case null`, or use `case null, default` if sharing the fallback. |
| Is `default` placed last? | Move `default` to the end; do not place pattern or null branches after it. |

A `switch` expression must always be exhaustive. An enhanced `switch` statement with patterns or a `null` label must also be exhaustive. Even though the compiler accepts a switch with `default`, that does not mean null is handled; treat null as a separate input case.

## 8. Conclusion

Unnamed variables and patterns eliminate unnecessary names, while pattern switch expresses multi-branch handling by data type and record structure. When combining them, remember:

- `String _` is a type pattern with an unnamed pattern variable; `_` in `Point(int x, _)` is an unnamed pattern in a component position.
- Labels are evaluated in order; an earlier unguarded pattern can dominate a specific branch after it.
- `when` guards allow splitting a type into narrower cases before a general branch.
- `default` does not accept a null selector. Use `case null` or `case null, default` when null must be handled.
- Record patterns do not match a null selector, yet an unnamed component pattern `_` still matches a record component whose value is null.

These rules belong to current Java syntax: pattern matching for `switch` has been official since Java 21, and unnamed variables and patterns have been official since Java 22. No preview flag is required to use the examples in this article.

## References

- [JEP 456 – Unnamed Variables & Patterns (Java 22)](https://openjdk.org/jeps/456)
- [JEP 441 – Pattern Matching for switch (Java 21)](https://openjdk.org/jeps/441)
- [Pattern Matching with switch – Java SE 25 Language Guide](https://docs.oracle.com/en/java/javase/25/language/pattern-matching-switch.html)
- [Java Language Specification, Java SE 25 – §14.11 switch statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11)
- [Java Language Specification, Java SE 25 – §14.30 patterns](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.30)
