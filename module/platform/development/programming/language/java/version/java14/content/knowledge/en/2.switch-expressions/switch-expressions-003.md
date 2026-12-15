# Selector Types and `case` Constants in Java 14 `switch` Scope

## 1. Goals and Version Scope

When writing `switch (selector)`, the **selector** is the expression evaluated once to choose a processing branch; **`case` labels** are the values that can match the result of that expression. Java 14 standardized `switch` expressions (value-returning `switch`), while continuing to support `switch` statements. Both forms must obey the same **Java 14** rules for selector types and `case` constants.

This lesson focuses on the rules **when compiling targeting Java 14**, such as with `javac --release 14`. This remains essential knowledge for understanding and maintaining Java 14 code as well as traditional constant-based `switch` branches. Newer Java releases have expanded `switch` (notably since Java 21); therefore, do not apply Java 14's restriction list to claim that all modern `switch` syntax shares the same limits.

## 2. Selector Types Accepted by Java 14

| Group | Type of expression in `switch (...)` | Form of `case` value | Example |
| --- | --- | --- | --- |
| Primitive integers | `byte`, `short`, `char`, `int` | Integer/character constant compatible with the selector type | `case 1`, `case 'A'` |
| Corresponding wrapper types | `Byte`, `Short`, `Character`, `Integer` | Constant compatible with the corresponding primitive type; wrapper value is unboxed when matching | `case 200` |
| Enumerations | A specific `enum` type | Enum constant belonging to **that exact** type; in Java 14, written without the type name | `case RUNNING` |
| Strings | `String` | Compile-time constant `String` | `case "OK"` |

**Invalid as selectors in Java 14:** `long`, `Long`, `float`, `Float`, `double`, `Double`, `boolean`, `Boolean`, `Object`, or arbitrary class types. For example, `switch (someLong)` or `switch (someBoolean)` does not compile at the Java 14 language level. Do not generalize this rule to every newer Java version: Java 21 allows more reference types via pattern matching for `switch`, while certain primitive extensions in newer versions have preview status depending on the release.

Key points about matching behavior:

- For numbers and characters, matching compares the constant's **value**; `char` can match an integer constant representing the same UTF-16 code unit if the value is valid for `char`.
- For `enum`, matching checks a specific enum constant, not the enum's string name. `case RUNNING` is valid only if the selector has an enum type containing the constant `RUNNING`.
- For `String`, matching compares content using semantics equivalent to `String.equals`, **case-sensitively**; it is not a reference comparison via `==`.
- If the selector is `Byte`, `Short`, `Character`, `Integer`, `String`, or an `enum` and evaluates to `null`, a Java 14 `switch` throws `NullPointerException` before running any branch, including `default`.

## 3. Requirements for a Value to Be a `case` Constant

### 3.1. Constant evaluated at compile time

For non-`enum` selectors, every `case` must use a **compile-time constant expression** that is also assignment-compatible with the selector type. Typical examples:

- Literals: `case 0`, `case 'B'`, `case "START"`.
- Expressions built entirely from constants: `case 2 + 3` (value 5), `case 'A' + 1` (value 66), `case "JA" + "VA"` (string `"JAVA"`).
- **Constant variables** of primitive or `String` type: `final int LIMIT = 10;` or `static final String READY = "READY";`, initialized with a constant expression.

The `final` keyword does **not automatically** make every variable a compile-time constant. `final int x = parseValue();` has a value known only at runtime; `static final Integer CODE = 200;` is also not a constant variable under Java rules because `Integer` is a reference type other than `String`. Consequently, neither can be **used directly as a `case`** in Java 14, despite `final`.

Values coming from regular variables, method parameters, function calls (even calls returning a fixed value), or computations requiring runtime data also do not qualify as `case` labels.

### 3.2. Constant must be compatible with the selector type

An integer constant of type `int` can be used for a `byte`, `short`, or `char` selector **if its value falls within the target type's representable range** under Java's constant assignment compatibility rules. For example:

| Selector | Valid label | Invalid label and reason |
| --- | --- | --- |
| `byte b` | `case 127` | `case 128`: exceeds `byte` range |
| `short s` | `case 30000` | `case 40000`: exceeds `short` range |
| `char c` | `case 65`, `case 'A'` (if in two separate switches) | `case -1`: negative values cannot be represented by `char` |
| `int n` | `case 1 + 2` | `case 3L`: `long` constant is not compatible with `int` |
| `String text` | `case "a" + "b"` | `case 123`: not a `String` |
| `Status status` | `case RUNNING` | `case "RUNNING"`: string is not an enum constant |

There must be **no duplicate `case` values** within the same `switch` block, even when written as different expressions: `case 3` and `case 1 + 2` cause a compile error. Similarly, `case 'A'` and `case 65` in the same `switch (char)` are duplicate values.

### 3.3. Specifically for `enum`

In Java 14, given `enum Status { NEW, RUNNING, DONE }`, labels must be the enum constant names **without the type-name prefix**: `case NEW` or `case RUNNING`. Writing `case Status.RUNNING` is not valid enum label syntax in Java 14. Rules for qualified enum labels can differ in newer Java versions, so you must check the exact `--release` target when compiling.

## 4. A Complete, Runnable Java 14 Example

Save the code as `SwitchSelectorDemo.java`:

```java
public class SwitchSelectorDemo {
    enum Status { NEW, RUNNING, DONE }

    static final int SUCCESS_CODE = 200;
    static final String KEYWORD = "java" + "14";

    public static void main(String[] args) {
        byte priority = 2;
        String priorityName = switch (priority) {
            case 1, 2 -> "low";
            case 3 -> "high";
            default -> "other";
        };

        char letter = 'B';
        String letterGroup = switch (letter) {
            case 'A', 66 -> "A/B"; // 66 is the code for 'B'
            default -> "other";
        };

        Status status = Status.RUNNING;
        String statusName = switch (status) {
            case NEW -> "new";
            case RUNNING -> "in progress";
            case DONE -> "done";
        };

        Integer httpCode = 200;
        String httpMessage = switch (httpCode) {
            case SUCCESS_CODE -> "OK";
            default -> "unknown";
        };

        String input = "java14";
        String tokenStatus = switch (input) {
            case KEYWORD -> "valid";
            default -> "other";
        };

        System.out.println("Priority: " + priorityName);
        System.out.println("Character: " + letterGroup);
        System.out.println("Status: " + statusName);
        System.out.println("Code: " + httpMessage);
        System.out.println("String: " + tokenStatus);
    }
}
```

Compile with a JDK supporting the `--release 14` option and run:

```bash
javac --release 14 SwitchSelectorDemo.java
java SwitchSelectorDemo
```

Standard output:

```text
Priority: low
Character: A/B
Status: in progress
Code: OK
String: valid
```

Five points to observe:

1. `priority` has type `byte`; constants `1`, `2`, `3` all lie within `byte` range. The label `case 1, 2` combines multiple values in one branch.
2. `letter` has type `char`; `'A'` and `66` are both valid constants representing two distinct characters.
3. `status` is an enum; the labels are `NEW`, `RUNNING`, `DONE`, without the `Status.` prefix. The three labels cover the entire enum, so this expression needs no `default`.
4. `httpCode` is an `Integer`, unboxed to match the primitive constant `SUCCESS_CODE`.
5. `KEYWORD` is a string constant concatenated from literals at compile time, so it can serve as a label for a `String` selector.

## 5. `case` Labels in `switch` Statements and `switch` Expressions

Java 14 allows both of the following label styles:

```java
int score = 2;

// Expression: returns a value
String group = switch (score) {
    case 1, 2 -> "basic";
    case 3 -> "advanced";
    default -> "other";
};

// Statement: performs an action
switch (score) {
    case 1, 2 -> System.out.println("basic");
    case 3 -> System.out.println("advanced");
    default -> System.out.println("other");
}
```

The syntax `case 1, 2 ->` and `case 1, 2:` both allow multiple constants in one label. With `->`, execution does not continue into the next branch (no implicit fall-through). The `:` syntax is also valid in Java 14, but statement groups can fall through to subsequent branches unless an appropriate control-transfer statement such as `break` is used in statement form. Within **a single** `switch` block, do not mix `->` rules and `:` label groups.

When `switch` is an **expression**, it must cover every possible selector value. With an enum, listing all enum constants satisfies this without `default`; with integers or `String`, `default` is normally needed. If a `->` branch uses a statement block and needs to return a value from the block, use `yield`:

```java
int n = -3;
String description = switch (n) {
    case 0 -> "zero";
    default -> {
        String sign = n > 0 ? "positive" : "negative";
        yield sign;
    }
};
```

Note: the rule "an expression must cover all cases" is independent of the rule "`case` labels must be valid constants." A program with properly typed labels still fails to compile if a `switch` expression is not exhaustive.

## 6. `null`, `default`, and Correctness

The following example **compiles under Java 14 but throws `NullPointerException` at runtime**:

```java
String input = null;
String result = switch (input) {
    case "YES" -> "yes";
    default -> "other";
};
```

`default` only handles selector values that do not match the constants; it **does not catch `null`** in Java 14. `case null` is also invalid in this version. When the input can be `null`, check it before `switch`, such as `if (input == null) ...`, or explicitly specify that the input must not be `null`. From Java 21 onward, `switch` with pattern matching is standardized and supports `case null`; that is a feature of newer releases and does not apply when compiling with `--release 14`.

In a `switch` statement, `default` may be omitted; if no label matches, no branch runs. In a `switch` expression, exhaustiveness is mandatory as stated above. In maintainable code, use an enum when the state domain is finite and stable; use `String` when genuinely processing string inputs and keep case sensitivity in mind. Do not force type conversions just to use `switch` if doing so could alter the value or meaning of the data.

## 7. Common Errors and Fixes

| Situation | Cause | Correct resolution |
| --- | --- | --- |
| `switch (longValue)` with `long` | Selector is not a supported type in Java 14 | Choose another branching construct or convert data with range validation when appropriate |
| `switch (byteValue) { case 128 -> ... }` | Constant `128` exceeds `byte` range | Use an in-range constant or adjust the data type to match requirements |
| `case getCode()` | Method call is not a compile-time constant expression | Use a literal or valid constant variable; for dynamic conditions use another construct |
| `case SOME_INTEGER` with `static final Integer SOME_INTEGER = 1` | Wrapper type `Integer` does not create a constant variable | Use `static final int SOME_INTEGER = 1` |
| `case Status.RUNNING` when selector is `Status` | Qualified enum label is invalid in Java 14 | Write `case RUNNING` |
| `case 2` and `case 1 + 1` in the same switch | Two constants have the same value | Remove the duplicate label or merge the required logic |
| `case null` in Java 14 | Java 14 does not support `null` labels | Check for `null` before `switch` |
| `switch` expression lacks `default` and is incomplete | Expression does not cover all values | Add `default` or list all enum constants |
| `case "ok"` does not match `"OK"` | `String` matching is case-sensitive | Normalize input intentionally or declare the appropriate labels |

## 8. Self-Check

1. `byte b = 127;` with `case 127` and `case 128`: only `127` is valid because `128` is not assignable to `byte`.
2. `String s = "Java";` with `case "Ja" + "va"`: valid because literal concatenation is a compile-time constant evaluating to `"Java"`.
3. `enum Level { LOW, HIGH }`; with `switch (level)`: use `case LOW`, `case HIGH` in Java 14. If the expression covers both labels, `default` is not required.
4. Can `final int x = getValue();` be used as `case x`? **No**: the variable may be assigned only once, but its value is not known at compile time.
5. Does `switch (Boolean.TRUE)` compile with `--release 14`? **No**: `Boolean` is not among the selector types supported by Java 14.

**Key takeaway:** For Java 14, first verify the **selector type**, then verify that each **`case` constant is compile-time constant, type-compatible, and non-duplicate**; finally check **`null` handling and exhaustiveness** when writing a `switch` expression.

### Specifications

- [Java Language Specification, Java SE 14, §14.11 — Switch Statement](https://docs.oracle.com/javase/specs/jls/se14/html/jls-14.html#jls-14.11): selector types, case labels, compatibility, and matching.
- [Java Language Specification, Java SE 14, §15.28 — Switch Expressions](https://docs.oracle.com/javase/specs/jls/se14/html/jls-15.html#jls-15.28): requirements for `switch` expressions.
- [Oracle Java SE 21 Language Changes](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html): distinguishing extensions standardized after Java 14.
