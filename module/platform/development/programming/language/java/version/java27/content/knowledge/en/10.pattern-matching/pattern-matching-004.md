# Guards with `when` and Pattern Branch Precedence

In Java 27, **pattern matching for `switch`** allows choosing branches by a value's type and data structure. The `when` keyword adds a **guard** condition so that a pattern is selected only when it both matches the structure and satisfies a business rule. When multiple patterns can match the same value, **branch ordering** determines the outcome; the compiler also checks for cases where one branch is completely covered by a preceding branch (*dominance*).

This lesson belongs to the **Pattern matching** chapter of module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. The core material uses **pattern matching for switch** (finalized in Java 21, JEP 441) and **record patterns** (finalized in Java 21, JEP 440), both of which still apply in Java 27. The examples below do not require `--enable-preview`. Primitive pattern matching extensions that remain in preview in Java 27 are not used.

## 1. From Type Checks to Conditional Branches

Suppose a function receives an `Object` and needs to distinguish blank strings, short strings, long strings, integers, or other values. A `switch` expression can resolve this in order:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "Missing data";
        case String s when s.isBlank() -> "Blank string";
        case String s when s.length() <= 5 -> "Short string: " + s;
        case String s -> "Long string: " + s;
        case Integer n when n < 0 -> "Negative number";
        case Integer n -> "Integer: " + n;
        default -> "Other data type";
    };
}
```

An input of `"   "` enters the "Blank string" branch. `"Java"` enters "Short string". `"Java 27"` enters "Long string". With `Integer.valueOf(-2)`, the result is "Negative number". The unguarded `String s` and `Integer n` branches act as the **catch-all remaining cases** for each type.

It is important to distinguish:

- **Pattern** `String s` tests whether the value is a non-`null` `String` and binds that value to variable `s`.
- **Guard** `when s.isBlank()` is an additional condition evaluated **after** the pattern `String s` matches.
- **Switch rule** `-> ...` is the result/action selected when both the pattern and the guard succeed.

`when` attaches to a `case` label containing a **pattern**. It is not a replacement for `if` in arbitrary places and is not placed after a `case` containing only a single constant.

## 2. `when` Syntax and Guard Conditions

Common syntax:

```java
return switch (value) {
    case SomeType item when someBooleanExpression(item) -> resultA;
    case SomeType item -> resultB;
    default -> otherResult;
};
```

Here, `someBooleanExpression(item)` must return `boolean` or `Boolean`. If it is `Boolean` and equals `null`, unboxing throws `NullPointerException`. Therefore, design guards to return `boolean` explicitly and handle potentially `null` data directly inside the condition.

Flow for each guarded `case`:

1. Attempt to match the **pattern** against the selector value.
2. If the pattern does not match, **do not evaluate the guard**; check the next label.
3. If the pattern matches, initialize the pattern variables, then evaluate the guard.
4. If the guard is `true`, select the branch; if `false`, continue searching other branches.
5. If pattern matching or guard evaluation throws an exception, the `switch` completes abruptly with that exception; Java does **not** treat an exception as `false` to fall back to the next branch.

```mermaid
flowchart TD
    A["Input value"] --> B{"Does case pattern match?"}
    B -->|No| E["Check next case"]
    B -->|Yes| C{"Has when guard?"}
    C -->|No| F["Select branch"]
    C -->|Yes| D{"Guard returns true?"}
    D -->|Yes| F
    D -->|No| E
    E --> G["Continue in case order"]
```

Example guard with multiple conditions:

```java
static String check(Object value) {
    return switch (value) {
        case String s when !s.isBlank() && s.length() <= 20 ->
            "Valid label: " + s.strip();
        case String s -> "Label is blank or too long";
        case null -> "No label";
        default -> "Not a string";
    };
}
```

The `&&` operator performs short-circuit evaluation; the right-hand side is evaluated only when the left-hand side is true. Variable `s` has already been verified as a non-`null` `String` before the guard runs. For inputs that may contain leading/trailing whitespace, decide the business requirement clearly: this example measures length **before** `strip()`, so whitespace still counts toward the 20-character limit.

## 3. `case` Order Is Execution Priority Order

For non-`null` values, Java finds **the first applicable `case` label** in the `switch` block. Once a branch is selected, subsequent branches are not evaluated to choose another result. Thus, the order of overlapping guards is part of the business rules.

```java
static String discount(int amount) {
    return switch (Integer.valueOf(amount)) {
        case Integer n when n >= 2_000_000 -> "15% discount";
        case Integer n when n >= 500_000 -> "5% discount";
        case Integer n when n >= 0 -> "No discount";
        case Integer n -> "Invalid amount";
    };
}
```

With `amount = 2_500_000`, both of the first two guards could evaluate to true, but Java picks the **first branch**, yielding "15% discount". If you swap the order and put the 500,000 threshold first, the result becomes "5% discount". The compiler usually cannot detect this semantic bug: both guards are valid in type and order.

When ordering guards for priority levels:

- Handle **special or high-priority cases** first.
- Place **narrow** conditions (such as higher thresholds) before **broad** conditions (such as lower thresholds).
- Place the **unguarded** pattern as the fallback for the same type after the guarded patterns.
- Use an appropriate `default` branch when unlisted types need handling, remembering that a standalone `default` does not handle `null`.

## 4. Dominance: Covered Branches Are Rejected at Compile Time

**Dominance** is the static rule determining whether a `case` label is covered for all values it could accept by an earlier label. If so, the later label is a *dominated case label* and the compiler reports an error.

### 4.1. A Broad Type Pattern Must Not Precede a Narrow Type Pattern

The following code is **invalid**:

```java
// Deliberate compile-error example:
// static String bad(Object input) {
//     return switch (input) {
//         case CharSequence cs -> "Character sequence";
//         case String s -> "String"; // Dominated by CharSequence.
//         default -> "Other";
//     };
// }
```

Because `String` implements `CharSequence`, every `String` already matches `case CharSequence cs`. The `case String s` branch can never be selected. Fix it by placing the specific type first:

```java
static String textKind(Object input) {
    return switch (input) {
        case String s -> "String of length " + s.length();
        case CharSequence cs -> "CharSequence of length " + cs.length();
        case null -> "Missing data";
        default -> "Other type";
    };
}
```

This is why you should place **subtype patterns before supertype patterns** when type patterns have an inheritance relationship and are not restricted by guards.

### 4.2. An Unguarded Branch Must Come After Guarded Branches of the Same Pattern

The compiler also rejects the following code:

```java
// Invalid:
// static String bad(Object input) {
//     return switch (input) {
//         case String s -> "String";
//         case String s when s.isBlank() -> "Blank string"; // Dominated.
//         default -> "Other";
//     };
// }
```

An unguarded `case String s` accepts every string, so the blank-string branch after it is completely covered. The correct form:

```java
static String label(Object input) {
    return switch (input) {
        case String s when s.isBlank() -> "Blank string";
        case String s -> "Non-blank string";
        case null -> "Missing";
        default -> "Other value";
    };
}
```

**Exception to know:** `case String s when true`, whose guard is the constant `true`, is treated as **unguarded** for dominance checking. It can dominate subsequent labels just like `case String s`. By contrast, an ordinary guard like `s.isBlank()` is **not** considered by the compiler to cover every value of the pattern.

### 4.3. An Earlier Guard Does Not Guarantee the Compiler Will Recognize Every Logical Relationship

Example:

```java
static String classifyNumber(Integer value) {
    return switch (value) {
        case null -> "No number";
        case Integer n when n > 0 -> "Positive number";
        case Integer n when n > 10 -> "Greater than ten";
        case Integer n -> "Non-positive";
    };
}
```

The program **compiles**, yet the "Greater than ten" branch is never selected: every value greater than 10 already enters the `n > 0` branch. Java does not prove arbitrary logical implications between guard expressions. Dominance analysis based on types and patterns differs from proving all business rules.

Correct order if values greater than 10 need separation:

```java
static String classifyNumberBetter(Integer value) {
    return switch (value) {
        case null -> "No number";
        case Integer n when n > 10 -> "Greater than ten";
        case Integer n when n > 0 -> "Positive from 1 to 10";
        case Integer n -> "Non-positive";
    };
}
```

## 5. Constants, Guards, and Catch-All Patterns

When the selector's type supports constant labels, place **specific constants first, guards next, and unguarded patterns last**. Example with `Integer`:

```java
static String priority(Integer value) {
    return switch (value) {
        case null -> "No value";
        case 42 -> "Special value";
        case 0 -> "Zero";
        case Integer n when n > 0 -> "Positive other than 42";
        case Integer n -> "Negative number";
    };
}
```

If you move `case Integer n when n > 0` ahead of `case 42`, the constant label `42` may still satisfy the dominance rules with respect to guarded patterns, but at runtime the value 42 will be caught earlier by "Positive other than 42". Syntactically valid code **does not equal** correct business priority.

Conversely, placing an unguarded `case Integer n` **before** `case 42` causes the constant label below to be covered and results in a compilation error.

Scope note: with an `Object` selector, do not arbitrarily add `case 42` as you would for an `Integer` selector. Constant label validity depends on the selector type and `switch` compatibility rules. The `priority` example intentionally takes `Integer`.

## 6. `case null`, `default`, and Exhaustiveness

With pattern matching `switch`, `null` handling must be decided explicitly. `case null` catches `null`. **`default` does not automatically catch `null`**: if the selector is `null` and the block has no `case null` label, the program throws `NullPointerException`.

```java
static String render(Object input) {
    return switch (input) {
        case null -> "No data yet";
        case String s when s.isBlank() -> "Blank string";
        case String s -> s;
        default -> "Other object";
    };
}
```

The example above returns "No data yet" when `input == null`. The `case String s` label does not match `null`, even though `String` is the checked type.

When you want to combine behavior for `null` and remaining values, you can use:

```java
static String renderTogether(Object input) {
    return switch (input) {
        case String s when !s.isBlank() -> "String: " + s;
        case null, default -> "No valid string";
    };
}
```

`case null, default` is a valid combination; do not use `case null, String s`. If you choose to combine `null` with the fallback branch, make sure business logic truly treats those two situations as equivalent.

### 6.1. Switch Expressions Must Cover All Valid Values

A `switch` **expression** must have labels ensuring *exhaustiveness* under Java's static checks. Typically, with an `Object` selector and a few specific type patterns, use `default` to handle other types.

For a selector belonging to a **sealed hierarchy**, patterns can cover all permitted subtypes, so `default` is not necessarily required:

```java
sealed interface Decision permits Approved, Rejected {}
record Approved(String id) implements Decision {}
record Rejected(String reason) implements Decision {}

static String summary(Decision decision) {
    return switch (decision) {
        case Approved a -> "Approved " + a.id();
        case Rejected r -> "Rejected: " + r.reason();
    };
}
```

With `decision == null`, the example above still throws `NullPointerException`. Exhaustiveness over subclasses is **distinct** from `null` handling. If a new subtype is added to the sealed hierarchy and the source code is recompiled, the compiler can require updating the switch expression; therefore, do not use `default` merely to hide business cases that should be handled explicitly.

## 7. Guards with Record Patterns

A **record pattern** allows deconstructing a record directly in a `case` label. Component variables can be used in `when` to express finer-grained constraints.

```java
record Point(int x, int y) {}

static String position(Object value) {
    return switch (value) {
        case Point(int x, int y) when x == 0 && y == 0 ->
            "Origin";
        case Point(int x, int y) when x == 0 ->
            "On the Y-axis";
        case Point(int x, int y) when y == 0 ->
            "On the X-axis";
        case Point(int x, int y) ->
            "Point elsewhere";
        case null -> "No point";
        default -> "Not a Point";
    };
}
```

`Point(0, 0)` satisfies both the "Y-axis" and "X-axis" conditions, but the **Origin** branch comes first and is selected. With `Point(0, 7)`, the first branch is false and "On the Y-axis" is true. With `Point(3, 0)`, "On the X-axis" is selected.

The `Point(int x, int y)` patterns in each label are independent: variables `x` and `y` exist within the scope of their respective guard and branch body. If a record pattern does not match, that branch's guard does not run. With nested patterns, distinguish a non-match from an error raised during deconstruction; an exception during pattern matching does not make Java try the next branch.

## 8. Complete Runnable Example on Java 27

Create a file named `GuardPriorityDemo.java`:

```java
public class GuardPriorityDemo {
    record Point(int x, int y) {}

    static String describe(Object value) {
        return switch (value) {
            case null -> "Missing data";
            case Point(int x, int y) when x == 0 && y == 0 ->
                "Origin";
            case Point(int x, int y) when x == 0 ->
                "Y-axis";
            case Point(int x, int y) when y == 0 ->
                "X-axis";
            case Point(int x, int y) ->
                "Other point";
            case String s when s.isBlank() ->
                "Blank string";
            case String s when s.length() <= 5 ->
                "Short string";
            case String s ->
                "Long string";
            default -> "Unsupported";
        };
    }

    public static void main(String[] args) {
        Object[] samples = {
            new Point(0, 0),
            new Point(0, 5),
            new Point(4, 0),
            new Point(4, 5),
            "   ",
            "Java",
            "Java 27",
            null,
            10
        };

        for (Object sample : samples) {
            System.out.println(describe(sample));
        }
    }
}
```

Run:

```bash
java --version
java GuardPriorityDemo.java
```

Expected output:

```text
Origin
Y-axis
X-axis
Other point
Blank string
Short string
Long string
Missing data
Unsupported
```

The example uses only record patterns, `when`, and switch expressions that are official in Java 27. You can swap two `Point` guards to observe how priority changes when conditions overlap.

## 9. Distinguishing `when` from `instanceof` and `if`

The `when` guard is for `case` labels with patterns. When only testing a single object, pattern matching with `instanceof` combined with `&&` is often simpler:

```java
static boolean validName(Object value) {
    return value instanceof String s && !s.isBlank();
}
```

Do not write `value instanceof String s when !s.isBlank()`: that `when` syntax is invalid after `instanceof`. When there are multiple types or multiple distinct outcome rules, `switch` with guarded cases expresses both priority order and fallback cases in one structure.

With `if / else if`, you can express similar conditions, but you must repeat type checks and watch variable scoping. Choose `switch` when branches classify **one selector**, need a clear list of outcomes, and want the compiler to check dominance/exhaustiveness under `switch` rules.

## 10. Common Errors and Fixes

| Situation | Consequence | How to Handle |
|---|---|---|
| Placing `case String s` before `case String s when ...` | Dominance error: guarded branch is covered | Place guarded cases before unguarded fallback |
| Placing unguarded `CharSequence` before `String` | Dominance error: broad type shadows narrow type | Order specific types first |
| Placing broad guard `n > 0` before narrow guard `n > 10` | Code may compile, but narrow branch never runs | Order higher-priority conditions first |
| Placing constant `42` after guard `n > 0` | Can enter the positive branch before the special case | Prioritize specific constants first |
| Expecting `default` to catch `null` | Can throw `NullPointerException` | Add `case null` or `case null, default` |
| Using `when` after `instanceof` | Syntactically invalid | Use `instanceof Type x && condition(x)` |
| Guard returns `Boolean` equal to `null` | Unboxing causes `NullPointerException` | Return `boolean` or handle `null` safely |
| Guard has side effects like writing data or mutating state | Outcome depends on branch evaluation order and is hard to test | Keep guards pure checks; put actions in the selected branch |
| Using patterns for unstable primitive selectors | Requires enabling preview; API/syntax may change | Use selector types and patterns that are official in Java 27 |
| Assuming a `switch` expression covering subtypes handles `null` | Confuses exhaustiveness with null handling | Define `null` separately per the method contract |

## 11. Testing Branch Order and Boundary Values

When testing a function with guards, choose both values matching **multiple guards** and values matching no guard for a given type.

| Input | Expected Result in `GuardPriorityDemo.describe` | Rule Tested |
|---|---|---|
| `new Point(0, 0)` | `Origin` | Intersection of Y-axis and X-axis guards |
| `new Point(0, 1)` | `Y-axis` | First guard false, second guard true |
| `new Point(1, 0)` | `X-axis` | Third guard true |
| `new Point(1, 1)` | `Other point` | Unguarded fallback for the same type |
| `"  "` | `Blank string` | Whitespace string caught before length check |
| `""` | `Blank string` | Empty string |
| `"Java"` | `Short string` | Length less than or equal to 5 |
| `"Java 27"` | `Long string` | Length greater than 5 |
| `null` | `Missing data` | Explicit null label |
| `Integer.valueOf(10)` | `Unsupported` | Type without a dedicated pattern |

Another useful test is swapping the order of guarded branches for the same type and verifying that results change as expected. Boundary-value tests such as lengths 5/6 or thresholds 10/11 also catch `<` vs. `<=` bugs.

## 12. Checklist for Designing Clear `when` Branches

1. Clearly identify the **selector**'s type and whether it can be `null`.
2. List special cases, priority levels, and potentially overlapping conditions.
3. Place **specific constants and subtype patterns** before general patterns.
4. For a single type, place **guarded cases** before the **unguarded fallback**.
5. Ensure guards only read and inspect data; do not rely on side effects across branches.
6. Treat `case null` and `default` according to contract without conflating them.
7. Watch for compiler-reported **dominance** errors while independently testing logical priorities the compiler cannot prove.
8. For switch expressions, ensure valid types/values are exhaustively handled; consider sealed hierarchies to catch missing branches when the data model evolves.

A practical rule of thumb to remember: **specific patterns → high-priority guards → broader guards → unguarded pattern → remaining cases**, with `null` handled explicitly if input may be absent. Actual ordering must reflect business intent; Java's dominance checker only catches part of ordering errors.

## 13. Official References

- [Java SE 27 — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html): guide to `when`, dominance, pattern variable scope, and `case null`.
- [Java Language Specification, Java SE 27 — §14.11: The switch Statement](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.11): switch blocks, exhaustiveness, and runtime label selection.
- [Java Language Specification, Java SE 27 — §14.30: Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.30): pattern matching, applicability, and dominance relationships.
- [Java Language Specification, Java SE 27 — §6.3.3: Scope for Pattern Variables in case Labels](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-6.html#jls-6.3.3): scope of pattern variables in guards and case bodies.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): official feature since JDK 21.
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): record deconstruction patterns, official since JDK 21.
