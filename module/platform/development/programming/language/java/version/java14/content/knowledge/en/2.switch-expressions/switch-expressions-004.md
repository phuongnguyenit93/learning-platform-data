# Comma-Separated Multi-Constant `case` Labels in `switch` Expressions (Java 14+)

## 1. Purpose and Syntax

In a `switch` expression, a single `case` label can contain **multiple constants separated by commas**. As long as the tested value matches **one** of those constants, the same branch is selected. This syntax has been an official feature since Java 14 and remains usable in modern Java versions.

```java
String result = switch (code) {
    case 1, 2, 3 -> "Group A";
    case 4, 5    -> "Group B";
    default      -> "Other group";
};
```

Here, when `code` equals `1`, `2`, **or** `3`, it returns `"Group A"`. The comma is part of **a single `case` label**, not a logical OR (`||`) operator, not a numeric range, and it does not cause multiple executions. Each `->` branch produces a single result; no `break` is needed and there is no *fall-through* to the next branch.

General pattern: `case CONST_1, CONST_2, ... -> value;`. All constants in the same group must be compatible with the type of the expression inside `switch (...)` and share the same handling.

## 2. Complete Example: Grouping Days and Months

Save the following code to **`Main.java`**:

```java
public class Main {
    enum Day {
        MONDAY, TUESDAY, WEDNESDAY, THURSDAY,
        FRIDAY, SATURDAY, SUNDAY
    }

    static String dayType(Day day) {
        return switch (day) {
            case MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY
                -> "Weekday";
            case SATURDAY, SUNDAY
                -> "Weekend";
        };
    }

    static int quarter(int month) {
        return switch (month) {
            case 1, 2, 3   -> 1;
            case 4, 5, 6   -> 2;
            case 7, 8, 9   -> 3;
            case 10, 11, 12 -> 4;
            default -> throw new IllegalArgumentException(
                "Invalid month: " + month
            );
        };
    }

    public static void main(String[] args) {
        System.out.println(dayType(Day.MONDAY));
        System.out.println(dayType(Day.SUNDAY));
        System.out.println(quarter(3));
        System.out.println(quarter(11));
    }
}
```

Compile and run with JDK 14 or newer (such as JDK 17 or 21):

```bash
javac Main.java
java Main
```

Exact output:

```text
Weekday
Weekend
1
4
```

**Analysis:**

- With `Day.MONDAY`, the constant `MONDAY` is in the first label's list, so `switch` returns `"Weekday"`. With `SUNDAY`, the second branch returns `"Weekend"`.
- The two `case` labels of `dayType` list all seven `Day` values, so this `enum` `switch` expression does not need `default`. If a new `Day` constant is added later, branch coverage must be revisited upon compilation.
- With `quarter`, each group of three integers maps to a quarter number. Because `int` has infinitely many other values outside 1–12, the `default` branch handles invalid inputs. `throw` in this branch terminates with an exception instead of returning a quarter number.
- `return switch (...) { ... };` is a **value-producing expression**, so there is a semicolon after the closing `}`. Every branch must produce a value compatible with the method's return type.

## 3. What Values Can Be Used with Multiple Constants?

The example above uses `int` constants and `enum` constants. With `String`, multiple fixed strings can be grouped:

```java
static String handleCommand(String command) {
    return switch (command) {
        case "start", "run"  -> "Starting";
        case "stop", "quit"  -> "Stopping";
        default              -> "Unknown command";
    };
}
```

This is a **method snippet** to add inside a Java class, not a standalone program. `handleCommand("run")` returns `"Starting"`; `handleCommand("RUN")` returns `"Unknown command"` because string matching is case-sensitive.

The elements in the list must be **valid compile-time constants** for the selector type. You can use literals or `static final` constant variables initialized with constant expressions:

```java
static final int CODE_OK = 200;
static final int CODE_CREATED = 201;

static String statusName(int status) {
    return switch (status) {
        case CODE_OK, CODE_CREATED -> "Success";
        default -> "Other status";
    };
}
```

`CODE_OK` and `CODE_CREATED` are known at compile time. A regular variable assigned at runtime cannot stand in for a constant in a `case` list. For an `enum`, use the constant names directly according to the `switch` context, such as `case SATURDAY, SUNDAY`.

## 4. Execution Behavior and Differences from Legacy Syntax

These two forms produce the same result when `code` is `1` or `2`:

```java
// Grouping constants into one label
case 1, 2 -> "Basic";

// Equivalent way written as two separate branches
case 1 -> "Basic";
case 2 -> "Basic";
```

These are **two alternative forms**; you must not place both in the same `switch` because that would duplicate constants `1` and `2`. Grouping constants avoids repeating the branch body and reduces the risk of updating one branch while forgetting the other.

You can also use a comma-separated list of constants with colon-style labels in a `switch` expression:

```java
static String category(int code) {
    return switch (code) {
        case 1, 2:
            yield "Group A";
        case 3, 4:
            yield "Group B";
        default:
            yield "Other";
    };
}
```

This is a complete method when placed inside a Java class. With the `case ...:` syntax, `yield` transfers **the value** out of the `switch` expression. Colon syntax has more complex control-flow rules; when cases simply share a single result, `case A, B -> value` is easier to read and avoids fall-through.

For a branch that needs several steps before producing a value, use a block and `yield`; multiple constants can still be grouped:

```java
static String levelText(int level) {
    return switch (level) {
        case 1, 2 -> {
            String prefix = "Level ";
            yield prefix + "basic";
        }
        case 3, 4 -> "Level intermediate";
        default -> "Level other";
    };
}
```

The `case 1, 2` branch returns `"Level basic"` via `yield`. `yield` is used to supply the result of a **block inside a `switch` expression**; do not use `break` as a replacement for `yield`.

## 5. Rules and Common Pitfalls

| Situation | Key rule to remember |
| --- | --- |
| `case 1, 2, 3 -> ...` | One label matches any one of the three values, not the range 1 through 3. |
| `case "a", "b" -> ...` | Matches each string exactly, case-sensitively. |
| `case 1, 1 -> ...` | Invalid: duplicate constant value within the same `switch`. |
| Same constant in two different branches | Invalid: duplicate label values, even across separate branches. |
| `case 1 || 2 -> ...` | Wrong: `||` is a boolean logical operator, not a way to list `case` labels. |
| `case 1, threshold -> ...` when `threshold` is a runtime variable | Wrong: label values must be valid compile-time constants. |
| `switch` expression on `int` with only a few `case` branches | Must cover the remaining values, typically with `default`. |
| `->` syntax | No fall-through; no `break` needed between branches. |

The examples below are **intentionally invalid** to demonstrate compile errors; do not copy them into a runnable program:

```java
// Invalid: value 2 appears twice
return switch (number) {
    case 1, 2 -> "A";
    case 2, 3 -> "B";
    default -> "C";
};

// Invalid: regular variable is not a compile-time constant
int threshold = calculateThreshold();
return switch (number) {
    case 1, threshold -> "Group A";
    default -> "Other";
};
```

In the second snippet, assume `calculateThreshold()` is a method evaluated at runtime. The error is that `threshold` is not a compile-time constant, not the comma itself.

For a `switch` on a reference value (such as `String` or an `enum`), grouping multiple constants **does not automatically handle `null`**. When targeting compatibility with Java 14/17, validate or normalize the input before `switch`. `null`-handling extensions in newer Java releases are a separate topic.

## 6. When Should You Use It?

Use `case A, B, C -> result` when **multiple discrete values share the same business rule and the same result**, such as two weekend days, status codes handled identically, or synonymous commands. If the values need different handling, split them into separate branches. If the requirement is to check a continuous **range** or a compound condition, commas do not replace comparisons: choose an appropriate conditional construct before deciding on `switch`.

Short self-check example:

```java
static String grade(int score) {
    return switch (score) {
        case 0, 1, 2 -> "Low";
        case 3, 4    -> "Medium";
        case 5       -> "High";
        default     -> "Out of scale";
    };
}
```

`grade(2)` is `"Low"`, `grade(4)` is `"Medium"`, and `grade(6)` is `"Out of scale"`. Core takeaway: **commas combine constants sharing the same behavior into a single `case` label; each value can be declared only once, and the entire `switch` expression must still produce a result or throw an exception on every path**.
