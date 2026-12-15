# Controlled Refactoring of instanceof or if-else Chains to Pattern Switch

When a method tests the same value across multiple `instanceof` branches, the source code often repeats type checks and casts. Java 21's pattern switch lets you consolidate these branches into a single `switch`, while declaring pattern variables directly at each branch.

The conversion must preserve priority order, secondary conditions, `null` handling, and how many times expressions are evaluated. An arbitrary `if-else` chain cannot always be replaced mechanically with `switch`. This lesson focuses on recognizing suitable cases, converting each branch, and verifying semantics after the conversion.

Pattern matching for `switch` has been an official feature since Java 21. The examples use Java 21's `when` syntax and do not require enabling preview features.

## Learning objectives

After this lesson, you will be able to:

- Identify `instanceof` chains suitable for converting to pattern switch.
- Convert combined `instanceof` and `&&` conditions into guarded patterns using `when`.
- Preserve branch ordering and avoid dominance errors.
- Preserve behavior when the selector is `null` and when guards are not satisfied.
- Choose a switch statement or a switch expression depending on the code's purpose.
- Verify exhaustiveness and semantic changes before completing the refactor.

## 1. When should you convert to pattern switch?

Pattern switch fits when multiple branches classify a single value by type and perform corresponding actions. For example, a method that takes `Object` and handles `String`, `Integer`, or other types.

A common conditional chain:

```java
static String describe(Object value) {
    if (value == null) {
        return "null";
    } else if (value instanceof String text && !text.isBlank()) {
        return "text: " + text;
    } else if (value instanceof String text) {
        return "blank text";
    } else if (value instanceof Integer number && number >= 0) {
        return "non-negative: " + number;
    } else if (value instanceof Integer number) {
        return "negative: " + number;
    } else {
        return "other";
    }
}
```

The branches above share the same selector `value`, classify primarily by type, and have secondary conditions that depend only on the newly created pattern variable. This structure is well-suited for converting into a pattern switch.

Do not convert mechanically when branches:

- Test different expressions or objects without a single shared selector.
- Modify the tested value before running subsequent branches.
- Depend on the evaluation order or side effects of multiple method calls.
- Have complex boolean conditions that cannot be expressed equivalently with a guard.
- Use `if` branches to execute multiple independent business steps rather than classifying one value.

In those cases, keep the conditional structure or extract the classification part into a separate method before considering switch.

## 2. Converting `instanceof` combined with conditions into guarded patterns

In Java 21, a guarded pattern uses the `when` keyword after a type pattern:

```java
case String text when !text.isBlank() -> "non-blank";
```

The part before `when` specifies the type and creates the pattern variable. The guard expression is evaluated when the pattern matches; it can use that pattern variable. If the guard evaluates to `false`, that case label is not selected and switch evaluation continues with subsequent labels.

Here is the direct conversion of an `instanceof` condition combined with `&&`:

```java
if (value instanceof String text && !text.isBlank()) {
    // handle non-blank text
}
```

into:

```java
case String text when !text.isBlank() -> {
    // handle non-blank text
}
```

Do not use `case String text && ...` syntax. In Java 21 pattern switch, guard conditions are written using `when`.

### 2.1. Complete conversion example

The method from the previous section can be rewritten as a switch expression:

```java
static String describe(Object value) {
    return switch (value) {
        case String text when !text.isBlank() -> "text: " + text;
        case String text -> "blank text";
        case Integer number when number >= 0 -> "non-negative: " + number;
        case Integer number -> "negative: " + number;
        case null -> "null";
        default -> "other";
    };
}
```

The two `String` cases correspond to the two `String` checks in the original conditional chain. If the guard `!text.isBlank()` is `false`, the switch continues to the unguarded `String` case. Likewise, a negative `Integer` fails the `number >= 0` guard and is handled by the next `Integer` case.

`default` handles remaining types. `case null` preserves the explicit null check at the start of the original `if-else` chain.

## 3. Preserving branch order and avoiding dominance

An `if-else` chain executes the first branch whose condition is true. Pattern switch also evaluates case labels in order, but the compiler enforces dominance rules to prevent a case that can never be selected because an earlier case completely covers it.

The following example is invalid:

```java
static String describe(Object value) {
    return switch (value) {
        case CharSequence text -> "sequence";
        case String text -> "string"; // compile error: dominated
        default -> "other";
    };
}
```

`String` implements `CharSequence`. Because the `CharSequence` case has no guard, every `String` value already matches in the earlier case; the subsequent `String` case can never be selected.

Reorder so that the more specific type appears first:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "string";
        case CharSequence text -> "other sequence";
        default -> "other";
    };
}
```

When converting a conditional chain, organize the order according to type subsumption:

- Place subtypes or specific types before supertypes or general types.
- Place cases with specific guards before unguarded cases of the same type.
- Place fallback cases after cases requiring dedicated handling.
- Preserve order among guards if multiple conditions can be true simultaneously.

For instance, the following guards must retain their original priority order:

```java
return switch (value) {
    case String text when text.length() > 20 -> "long";
    case String text when text.length() > 5 -> "medium";
    case String text -> "short";
    default -> "other";
};
```

If you move `text.length() > 5` ahead, strings longer than 20 characters also match that case and never reach the `long` case. A `false` guard allows the switch to keep checking later cases, so an unguarded case of the same type is usually placed after guarded cases.

## 4. Handling `null` consistently with the legacy conditional chain

This is the most error-prone point during refactoring. In a pattern switch on a reference selector, `null` does not match type patterns and is also not handled by `default`. Without `case null`, the switch throws `NullPointerException` when the selector is null.

Meanwhile, the expression `null instanceof String` evaluates to `false`. Therefore, an `if-else` chain without a separate null check normally falls through to the final `else` branch.

Legacy example:

```java
static String classify(Object value) {
    if (value instanceof String text) {
        return "text";
    }
    return "not text";
}
```

With `value == null`, the method returns `"not text"`. When converting to switch, preserve that behavior:

```java
static String classify(Object value) {
    return switch (value) {
        case String text -> "text";
        case null -> "not text";
        default -> "not text";
    };
}
```

If the legacy chain had a dedicated null branch, convert that branch into `case null`:

```java
if (value == null) {
    return "missing";
} else if (value instanceof String text) {
    return text;
}
return "other";
```

```java
return switch (value) {
    case null -> "missing";
    case String text -> text;
    default -> "other";
};
```

Do not assume `default` can replace `case null`. If business logic wants null to raise an error, you can keep that behavior explicitly by checking before the switch or intentionally letting the switch throw `NullPointerException`; the important thing is to make a deliberate decision based on legacy behavior and the method's contract.

## 5. Choosing switch expression or switch statement

If the `if-else` chain returns a value from each branch, a switch expression usually expresses the intent more clearly:

```java
static int lengthOf(Object value) {
    return switch (value) {
        case String text -> text.length();
        case java.util.Collection<?> items -> items.size();
        case null -> 0;
        default -> -1;
    };
}
```

If each branch performs an action and does not produce a shared value, use a switch statement:

```java
static void logValue(Object value) {
    switch (value) {
        case String text -> System.out.println("text: " + text);
        case Integer number when number >= 0 ->
            System.out.println("positive: " + number);
        case Integer number -> System.out.println("negative: " + number);
        case null -> System.out.println("null");
        default -> System.out.println("other");
    }
}
```

Arrow rules (`->`) have no fall-through like traditional colon-style label groups. This is the right choice when each pattern represents an independent branch and helps prevent accidentally running into the next branch.

If a branch of a switch expression needs multiple statements, use a block and `yield` to return the result:

```java
static String normalize(Object value) {
    return switch (value) {
        case String text -> {
            String normalized = text.strip();
            yield normalized.toLowerCase(java.util.Locale.ROOT);
        }
        case null -> "";
        default -> "unsupported";
    };
}
```

## 6. Preserving evaluation order and side effects

An `if-else` chain may evaluate an expression in multiple places:

```java
if (readCurrentValue() instanceof String text) {
    use(text);
} else if (readCurrentValue() instanceof Integer number) {
    use(number);
} else {
    handleOther();
}
```

`readCurrentValue()` may be called twice if the first branch does not match. A switch evaluates its selector only once:

```java
switch (readCurrentValue()) {
    case String text -> use(text);
    case Integer number -> use(number);
    case null -> handleOther();
    default -> handleOther();
}
```

The two snippets are equivalent only if calling `readCurrentValue()` repeatedly produces no observable difference and the returned value does not change. Both `case null` and `default` call `handleOther()` to preserve the final branch of the legacy chain. If the call has side effects, reads mutable state, or returns different values over time, the conversion changes behavior.

Before refactoring, decide clearly which value is being classified. If business logic requires reading only once, store the result in a local variable and use that variable in the conditional chain or switch:

```java
Object current = readCurrentValue();

return switch (current) {
    case String text -> handleText(text);
    case Integer number -> handleNumber(number);
    case null -> handleMissing();
    default -> handleOther();
};
```

Pattern switch also invokes accessors when encountering record patterns. If an accessor has side effects or throws an exception, deconstruction can produce observable behavior. Keep accessors simple and stable, and avoid I/O or state mutations during matching.

## 7. Checking exhaustiveness of switch expressions

A switch expression must be exhaustive: the compiler must determine that every possible value of the selector type is handled by a case label. For open types like `Object`, `default` is usually needed to handle remaining cases.

With a sealed hierarchy, the compiler can determine the permitted subtypes and allow full enumeration without needing `default`:

```java
sealed interface Shape permits Circle, Rectangle {}

record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

static double area(Shape shape) {
    return switch (shape) {
        case Circle circle -> Math.PI * circle.radius() * circle.radius();
        case Rectangle rectangle -> rectangle.width() * rectangle.height();
    };
}
```

If the hierarchy is extended and a new permitted subtype is added, the compiler can require updating the switch expression to handle that type. This is a benefit of converting a hierarchy-classifying conditional chain to switch: missing branches can be caught at compile time.

Exhaustiveness does not change null rules. The switch expression on `Shape` in the example above still throws `NullPointerException` if `shape` is null. If null is a valid business state, add `case null` and return or handle an appropriate value.

With switch statements, proactively decide how to handle remaining cases and null. Do not rely on switch expressions or switch statements having exhaustiveness checks to replace business requirements for these inputs.

## 8. Controlled refactoring workflow

When converting an `instanceof` or `if-else` chain, follow these steps:

1. **Choose the selector:** identify the exact single value being classified. If an expression is evaluated multiple times, consider storing its result in a local variable and determine whether changing the evaluation count affects behavior.
2. **Record branch order:** list each type, secondary condition, and fallback branch in the exact order of the legacy chain.
3. **Convert conditions to patterns:** replace `instanceof Type variable` with `case Type variable`; replace combined conditions with `when` guards when the guard expression preserves the exact meaning.
4. **Check type relationships:** place subtypes before supertypes and guarded cases before unguarded cases of the same type to avoid dominance and preserve priority.
5. **Handle null:** determine what the legacy chain did when the selector was null; add `case null` if that behavior must be preserved.
6. **Choose the switch form:** use a switch expression when branches produce a value; use a switch statement when branches perform actions.
7. **Check exhaustiveness:** ensure the switch expression covers all possible types, especially when the selector is a sealed hierarchy.
8. **Compare behavior:** test inputs for every type, subtype, true/false guard, null, and unsupported type; also check side effects and method invocation counts.

## 9. Post-conversion testing checklist

| Case | What to verify |
|---|---|
| Each supported type | Selects the right case and returns the same result as the legacy chain |
| Subtype and supertype both appear | Specific case is not preempted by general case |
| Guard is true | Selects the branch with the matching guard |
| Guard is false | Continues checking later cases and finally reaches fallback if appropriate |
| `null` value | Preserves legacy behavior; does not accidentally raise `NullPointerException` |
| Unsupported type | Enters `default` or the defined fallback behavior |
| Selector expression with side effects | Evaluation count and execution order do not alter business logic unexpectedly |
| Sealed hierarchy is extended | Switch expression remains exhaustive after adding a subtype |

In particular, include tests for values right on guard boundaries. For `number >= 0`, test `0`, positive numbers, and negative numbers. For `text.length() > 5`, test strings of length 5 and 6 to catch operator changes or branch-ordering bugs.

## 10. Selection guidelines

- Use pattern switch when multiple branches classify a single selector by type and can be expressed with clear pattern cases.
- Use `when` for secondary conditions tied to pattern variables; do not force conditions into pattern syntax.
- Preserve the priority order of the legacy chain while complying with case label dominance.
- Handle null explicitly when needed; `default` does not accept null.
- Change the selector's evaluation count only after confirming it causes no observable change in behavior.
- Prefer arrow rules so each branch is independent with no fall-through.
- Use switch expressions and sealed hierarchies when you want compiler assistance in checking exhaustiveness.

Pattern switch consolidates classification logic into a readable construct and helps the compiler catch certain ordering or coverage errors. The quality of a refactor still depends on preserving the input contract, condition ordering, null behavior, and program side effects.

## References

- [Java Language Specification, Java SE 21 — §14.11 Switch Statements](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): switch statements, pattern case labels, and evaluation rules.
- [Java Language Specification, Java SE 21 — §14.11.1.2 Dominance of Case Labels](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1.2): dominance rules and case label ordering.
- [Java Language Specification, Java SE 21 — §15.28 Switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28): switch expressions, exhaustiveness, and expression results.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): pattern switch finalized in Java 21, guarded patterns, and null handling.
- [Java Language Changes for Java SE 21](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html): official language changes in Java 21.
