# No Duplicate `case` Constants Rule in `switch` Expressions (Java 14+)

## 1. Goals and Core Rule

In a `switch` expression, each `case` branch specifies one or more values that can match the expression inside `switch (...)`. **Within the same `switch` block, no two `case` constants may have the same value**. The compiler checks this during compilation and reports an error if duplicates are found, even when the two branches are written differently or have different bodies.

This rule was established when `switch` expressions became an official feature in Java 14 (JEP 361) and **still applies in modern Java**. It also applies to `switch` statements, for both arrow syntax (`->`) and colon syntax (`:`).

The following example **does not compile** because `1 + 1` and `2` both evaluate to `2`:

```java
int code = 2;
String text = switch (code) {
    case 2 -> "Two";
    case 1 + 1 -> "Also two"; // ERROR: duplicate case value 2
    default -> "Other value";
};
```

This is a **compile-time error** (typically reported as `duplicate case label`), not a case where the JVM picks the first branch and ignores the rest. Neither `default`, `break`, nor `yield` can make two duplicate labels legal.

## 2. What Counts as a Duplicate?

For constant `case` labels, Java compares the **constant values computed at compile time**, not just the surface spelling of the labels.

| Constant form | Example | Conclusion |
| --- | --- | --- |
| Integers written differently | `case 10` and `case 0xA` | Duplicate: both equal 10 |
| Constant arithmetic expressions | `case 3` and `case 1 + 2` | Duplicate: both equal 3 |
| Declared constants | `case 7` and `case LIMIT` when `LIMIT = 7` is a constant variable | Duplicate |
| Character and numeric code | `case 'A'` and `case 65` in an `int` `switch` | Duplicate: `'A'` has value 65 |
| Strings | `case "OK"` and `case "O" + "K"` | Duplicate: same string value `OK` |
| Enums | `case READY` repeated in two branches of the same `switch` | Duplicate: same enum constant |

For `String`, branch selection is based on **string content** (`equals`), not object reference identity. For strings concatenated from literals, the compiler knows the value before the program runs.

### 2.1. Duplicates across two different branches

```java
static final int CODE_OK = 200;
static final int ALSO_OK = 100 + 100;

// Snippet inside a method:
String message = switch (status) {
    case CODE_OK -> "OK";
    case ALSO_OK -> "Still OK"; // ERROR: both constants are 200
    default -> "Other";
};
```

Different variable names do not create distinct `case` values. `static final` only qualifies a label as a valid constant when its type and initializer meet the *constant variable* requirements; it does not guarantee uniqueness.

### 2.2. Duplicates inside a single grouped label

```java
String group = switch (n) {
    case 1, 1 -> "Group A"; // ERROR: 1 repeated inside the same list
    default -> "Other";
};
```

The grouped label syntax `case 1, 2 -> ...` is valid **only when each constant has a distinct value**. The comma combines multiple valid values into one branch; it does not bypass duplicate checking. The rule applies across the **entire block**: if `case 1, 2` already uses `2`, you cannot add `case 2` below it.

### 2.3. Duplicates with `enum` or `String`

```java
enum State { READY, RUNNING }

// Snippet inside a method taking parameter State state:
String result = switch (state) {
    case READY -> "Ready";
    case RUNNING -> "Running";
    case READY -> "Duplicate READY"; // ERROR: enum constant READY repeated
};
```

```java
// Snippet inside a method taking String command:
String action = switch (command) {
    case "START" -> "Start";
    case "ST" + "ART" -> "Start again"; // ERROR: two strings with the same value
    default -> "Unknown";
};
```

Two branches `case "start"` and `case "START"` are not considered duplicates because Java is case-sensitive; however, they should only be used if the application genuinely treats the two input values differently.

## 3. Valid Example Runnable from Java 14 Onward

Save the following program as **`UniqueCaseExample.java`**:

```java
public class UniqueCaseExample {
    private static final int NEW = 1;
    private static final int PROCESSING = 2;
    private static final int DONE = 3;

    public static void main(String[] args) {
        int status = PROCESSING;

        String description = switch (status) {
            case NEW -> "New";
            case PROCESSING -> "Processing";
            case DONE -> "Done";
            default -> "Unknown";
        };

        System.out.println(description);
        System.out.println(group(1));
        System.out.println(group(3));
    }

    static String group(int status) {
        return switch (status) {
            case 1, 2 -> "Incomplete";
            case 3 -> "Completed";
            default -> "Other";
        };
    }
}
```

Compile and run with JDK 14+ (such as JDK 17 or 21):

```bash
javac UniqueCaseExample.java
java UniqueCaseExample
```

Output:

```text
Processing
Incomplete
Completed
```

Why is this valid?

- In the first `switch (status)`, the constants `NEW`, `PROCESSING`, and `DONE` are `1`, `2`, and `3` respectively: no duplicates.
- In the `switch` inside `group`, `case 1, 2` combines **two distinct values**; `case 3` uses the remaining value.
- Reusing `1`, `2`, and `3` across **two separate `switch` blocks** is completely valid: duplicate checking is scoped per `switch` block, not across the entire method or class.
- `default` handles all remaining integer values, making both `switch` expressions exhaustive with compatible return values. `->` branches do not *fall through* to subsequent branches.

To verify exact Java 14 syntax compatibility when using a newer JDK, you can run `javac --release 14 UniqueCaseExample.java` and then `java UniqueCaseExample`.

## 4. Verifying the Compile Error and How to Fix It

Here is a standalone **intentionally invalid** example, saved as `DuplicateCaseExample.java`:

```java
public class DuplicateCaseExample {
    public static void main(String[] args) {
        int code = 2;
        String label = switch (code) {
            case 2 -> "Two";
            case 1 + 1 -> "Duplicate two"; // ERROR: duplicates case 2
            default -> "Other";
        };
        System.out.println(label);
    }
}
```

Run:

```bash
javac DuplicateCaseExample.java
```

The result is a **compilation failure** reporting a duplicate `case` label (typically `duplicate case label`; exact line/column and wording depend on the `javac` version). Because no valid program is produced, there is **no program stdout**.

The fix depends on your intent:

**Two spellings of the same value:** keep only **one** label for that value.

```java
String label = switch (code) {
    case 2 -> "Two";
    default -> "Other";
};
```

**Two *distinct* values sharing one result:** combine them in a single label, never two duplicate constants.

```java
String label = switch (code) {
    case 1, 2 -> "One or two";
    default -> "Other";
};
```

**Two business conditions that must be distinguished yet share the same code:** redesign the codes/states to have distinct values, or check the extra condition inside **one** branch instead of duplicating `case` labels.

## 5. Distinguishing Related Rules

### 5.1. Constant `case` labels must be known at compile time

A constant `case` expression must be a **constant expression** (or an enum constant name). For example, `static final int A = 2;`, `1 + 1`, and `"O" + "K"` can be resolved at compile time. By contrast, having the `final` keyword is **not necessarily** enough:

```java
final int runtimeCode = Integer.parseInt("2");

// Snippet inside a method:
String text = switch (code) {
    case runtimeCode -> "Two"; // ERROR: not a constant expression
    default -> "Other";
};
```

Here the error is **`constant expression required`**, which is distinct from **`duplicate case label`**. If the logic depends on runtime-computed data, use `if/else` or redesign the branching values; do not try to use runtime variables as constant `case` labels.

### 5.2. `default` and exhaustiveness do not replace uniqueness

- A `switch` block can have at most **one** `default` label. `default` is not a constant value that can mask a repeated label.
- A `switch` expression must cover all possible values (*exhaustive*). For `int` or `String`, `default` is usually needed; for an `enum`, listing every enum constant makes `default` unnecessary. **Exhaustiveness** and **non-duplicate labels** are two separate requirements: satisfying one does not automatically satisfy the other.
- The difference between `->` and `:` affects execution flow, but **does not affect** the unique `case` constant rule. The `:` form in a `switch` expression can use `yield` to return a result; constants still cannot be repeated.

```java
// Invalid snippet inside a method:
String text = switch (code) {
    case 1:
        yield "One";
    case 1 + 0: // ERROR: still 1 even with ':' syntax
        yield "Duplicate one";
    default:
        yield "Other";
};
```

### 5.3. Scope with newer Java versions

Java 21 adds pattern `case` labels and `case null` handling in `switch` under their own rules. **The rule against two `case` constants having the same value remains unchanged.** `case null` and `default` labels also have their own limits (at most one of each per block). A pattern dominating a later branch (*dominated label*) is a separate issue from duplicate **`case` constants**; do not conflate the two checks.

The runnable examples above only use syntax official since **Java 14**, so they remain suitable when compiling with `--release 14`.

## 6. Checklist When Resolving `duplicate case label`

1. Identify the exact **`switch` block** containing the error; do not mix labels from other `switch` blocks.
2. List every constant across all `case` labels, including comma-separated items.
3. Evaluate constant expressions (`1 + 1`, `0xA`, concatenated strings, eligible `static final` constants, enum constants) and look for **duplicate values**, not just duplicate names.
4. Keep one branch per value. Group labels **only when distinct values** share one result; if different behaviors are required, use distinct input codes or branch conditionally inside the branch body.
5. Recompile with `javac`. When the project targets Java 14 compatibility, also verify with `javac --release 14` on a JDK supporting that option.

### Quick Self-Check

Given `static final int LIMIT = 6;`, do the following pairs conflict inside the same `switch (int)`?

| Labels | Assessment | Reason |
| --- | --- | --- |
| `case 6` and `case LIMIT` | **Duplicate** | `LIMIT` is the constant `6` |
| `case 2 + 4` and `case 0x6` | **Duplicate** | Both equal `6` |
| `case 5, 6` and `case 7` | **Valid for uniqueness** | Three distinct values: `5`, `6`, `7` |
| `case "a"` and `case "A"` in `switch (String)` | **Not duplicate** | Case-sensitive |

When reviewing a complete `switch` expression, also verify label type compatibility with the selector type and exhaustiveness across all cases.

## Still-Applicable Official Specifications

- [Java Language Specification, `14.11.1 — Switch Blocks (Java SE 21)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1): rule prohibiting two `case` constants with the same value in one `switch` block, and `default`/`null` limits.
- [Java Language Specification, `15.29 — Constant Expressions (Java SE 21)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.29): constant expressions permitted in `case` labels.
- [Oracle Java 14 — Switch Expressions](https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html): `->` syntax, `yield`, and exhaustiveness requirements of `switch` expressions.
