# Declaring case null and case null, default

In Java 21, a switch can explicitly handle the `null` value using a `case null` label. When you want to share a single branch for `null` and any values not handled by preceding branches, you can write `case null, default`. These two declarations give you control over how a pattern switch behaves on nullable inputs while avoiding the common misconception that `default` automatically catches `null`.

The examples in this lesson use switch and pattern matching syntax finalized in Java 21. There is no need to enable preview or pass `--enable-preview`.

## 1. Why declare case null?

When the selector is a reference-type expression, Java 21 does not automatically turn `null` into a `default` case. If the selector evaluates to `null` and the switch has no `case null` label, executing the switch terminates with a `NullPointerException`.

This also holds true when the switch has type patterns. A type pattern such as `String text` matches only a non-null object of the compatible type; it does not match `null`.

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "Text: " + text;
        default -> "A different value";
    };
}
```

With `describe("Java")`, the `String text` branch is selected. With an integer, the `default` branch is selected. However, calling `describe(null)` causes the switch to throw `NullPointerException`; the `default` branch does not run.

To handle null inputs, you must add a `case null` label or combine `null` with `default`. This rule applies to switch expressions and switch statements with reference-type selectors.

## 2. Using case null to handle null separately

`case null` is a label dedicated to a selector whose value is `null`. It does not declare a pattern variable and does not match other values.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "No value was supplied";
        case String text -> "Text: " + text;
        case Integer number -> "Number: " + number;
        default -> "Unsupported type";
    };
}
```

Results of calls:

```java
describe(null);       // No value was supplied
describe("Java 21");  // Text: Java 21
describe(21);         // Number: 21
describe(3.14);       // Unsupported type
```

With `case null`, the program can clearly distinguish three situations: missing input, input of a supported type, and input of another type. This is useful when `null` carries a distinct business meaning, such as a user not entering a value or a data field not yet being set.

### Case null in a switch statement

`case null` can also be used in a switch statement when performing actions instead of returning a value:

```java
static void printValue(Object value) {
    switch (value) {
        case null -> System.out.println("Input is missing");
        case String text -> System.out.println("Text: " + text);
        default -> System.out.println("Other value");
    }
}
```

Each branch uses a switch rule `->`, so only the body of the matched branch executes. If a switch statement uses pattern labels, the switch must cover non-null cases according to the exhaustiveness rules of enhanced switch.

## 3. Using case null, default to combine null and remaining cases

When an application does not need to distinguish `null` from values that fail to match declared branches, Java 21 allows combining the two labels into one branch:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "Text: " + text;
        case null, default -> "Null or unsupported value";
    };
}
```

The `case null, default` label matches in two situations:

- The selector has value `null`.
- The selector is non-`null` but does not match any preceding `case` label.

Example:

```java
describe("Java"); // Text: Java
describe(null);    // Null or unsupported value
describe(21);      // Null or unsupported value
```

In this example, `String text` is checked first. Null values and all remaining values enter the same final branch. This is a concise way to write it when both situations share the same handling, such as returning a fallback message, logging, or choosing a default value.

`case null, default` is a combined label, not two separate branches. Consequently, its body cannot tell whether the selector was null or simply failed to match prior branches. If you need to distinguish the two situations, declare `case null` separately and add a separate `default`.

## 4. Comparing the two declarations

| Criterion | `case null` | `case null, default` |
|---|---|---|
| Matches null selector | Yes | Yes |
| Matches unhandled non-null values | No | Yes |
| Can distinguish null from other values | Yes, alongside other branches | No, because they share one branch body |
| Suitable when | Null requires distinct handling | Null and remaining cases share the same handling |

If you need three different handlers for null, a valid type, and unsupported types, write:

```java
return switch (value) {
    case null -> "Missing";
    case String text -> "Text: " + text;
    default -> "Unsupported";
};
```

If you only need to handle the valid type and group the rest into one branch, write:

```java
return switch (value) {
    case String text -> "Text: " + text;
    case null, default -> "Missing or unsupported";
};
```

## 5. Syntax rules when combining null and default

Java 21 allows combining `null` with `default` in the same `case` label:

```java
case null, default -> handleFallback();
```

In this combined label, `null` and `default` are the only two parts allowed together. You cannot combine `null` with an arbitrary pattern or constant case:

```java
// Invalid in Java 21:
case null, String text -> "Null or text";
case null, 0 -> "Null or zero";
```

If you need to handle null and a specific type with different behaviors, separate them into two labels:

```java
return switch (value) {
    case null -> "Missing";
    case String text -> "Text: " + text;
    default -> "Other";
};
```

`default` is the fallback branch for non-null values that have not matched prior labels. Because it covers all remaining cases, place `default` or `case null, default` after specific branches. Placing a catch-all label earlier makes later labels unselectable and can trigger compile-time dominance errors.

## 6. Case null and switch exhaustiveness requirements

A switch expression must be exhaustive, meaning it must cover all possible non-null values for the selector type. An enhanced switch statement, including a switch statement with pattern labels or a `null` label, must also be exhaustive. However, exhaustiveness does not automatically cover null: covering non-null values and handling null are two separate concerns.

The following example is not exhaustive if the selector has type `Object`:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Missing";
        case String text -> "Text: " + text;
        // Missing branch for other non-null values.
    };
}
```

It can be completed with `default`:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Missing";
        case String text -> "Text: " + text;
        default -> "Other";
    };
}
```

Or use the combined label if null and unsupported values share the same result:

```java
static String describe(Object value) {
    return switch (value) {
        case String text -> "Text: " + text;
        case null, default -> "Missing or other";
    };
}
```

With a sealed hierarchy, the compiler can prove the switch covers all non-null subtypes without needing `default`. Even so, if the selector can be null, you must still declare `case null` separately, or combine null with default if appropriate. Do not rely on a switch being exhaustive to assume null will be handled automatically.

## 7. Distinguishing null handling inside switch vs. null checking before switch

There are two common ways to define behavior on null input.

**Handle directly inside the switch:** use `case null` or `case null, default` when null is a case that the switch logic needs to classify.

```java
static String normalize(Object value) {
    return switch (value) {
        case null -> "";
        case String text -> text.trim();
        default -> value.toString();
    };
}
```

**Reject null before the switch:** use `Objects.requireNonNull` when null violates the method contract and execution should stop immediately:

```java
import java.util.Objects;

static String normalize(Object value) {
    Objects.requireNonNull(value, "value must not be null");

    return switch (value) {
        case String text -> text.trim();
        default -> value.toString();
    };
}
```

In the second approach, the exception is thrown at the input validation point with a clear message. No `case null` is needed because the method has proactively rejected that value before executing the switch.

Which approach to choose depends on the API contract. If null is valid data that should map to a dedicated result or state, handle it with `case null`. If null is a caller error, validate before the switch so the failure occurs right at the input boundary.

## 8. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Switch throws `NullPointerException` despite having `default` | `default` does not match a null selector | Add `case null` or use `case null, default` |
| `case String text` branch does not handle null | Type patterns do not match null values | Add a separate null label if needed |
| Cannot distinguish null from unsupported types | Both were combined into `case null, default` | Split `case null` and `default` into two branches |
| Syntax error when writing `case null, String text` | Null can only be combined with default in a combined label | Write a separate null label and a separate pattern label |
| Dominance error | `default` or `case null, default` appears before a specific label | Move specific labels before the fallback branch |
| Switch expression is not exhaustive | Null is handled, but other non-null values are not covered | Add `default` or list all permitted subtypes |

## 9. Checklist when designing null branches

Before finalizing a switch with a reference-type selector, ask yourself:

1. Can the selector receive null under the data contract?
2. Is null a business case needing dedicated handling or an invalid input?
3. If null is valid, does the null branch need a different result from unmatched values?
4. If both cases share the same behavior, does `case null, default` make the code easier to read?
5. Are specific labels placed before the fallback branch?
6. Is the switch expression or enhanced switch statement exhaustive for non-null values?
7. Do tests cover a null selector, values matching each pattern, and values falling into the fallback branch?

## Conclusion

In Java 21, `case null` handles a null selector separately, while `case null, default` combines null with all unhandled values into the same branch. A standalone `default` never substitutes for null handling. Choose the declaration according to your data contract, place specific branches before fallback branches, and verify exhaustiveness across all non-null values.

## References

- [Java Language Specification, Java SE 21 — The switch Statement (§14.11)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html)
- [Oracle Java SE 21 — Pattern Matching for switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html)
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
