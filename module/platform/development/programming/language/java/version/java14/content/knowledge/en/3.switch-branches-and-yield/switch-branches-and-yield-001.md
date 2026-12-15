# Arrow Labels `case ... ->` and Single Direct Results in `switch` Expressions (Java 14+)

## 1. Purpose

Starting in Java 14, **`switch` expressions** are a standard feature: a `switch` construct can compute and **return a value** to assign to a variable, pass to a method, or return from the enclosing method. When each branch only needs to produce a single result, the most concise syntax uses **arrow labels**:

```java
String label = switch (status) {
    case 0 -> "Pending";
    case 1 -> "In progress";
    case 2 -> "Completed";
    default -> "Unknown";
};
```

This is an **illustrative code snippet**; the `status` variable must be declared with an appropriate type in the surrounding context.

In the syntax `case 1 -> "In progress";`:

- `case 1` is the label that matches the value of the expression after `switch (...)`.
- `->` separates the **label** from the **body** of the branch.
- `"In progress"` is the **direct result expression**; the value of this expression becomes the value of the entire `switch`.
- `;` terminates the switch rule. When `switch` appears inside an assignment or `return` statement, the `;` after `}` also terminates the enclosing statement.

**Core point:** for a simple branch, write `case VALUE -> resultExpression;`. You do not need `yield`, `break`, or `return` inside the branch.

## 2. How an Arrow Branch Works

When evaluating an arrow-label `switch` expression, Java proceeds in this order:

1. Evaluates the **selector** expression after `switch (...)`.
2. Finds the `case` label that matches that value. If no label matches, `default` is selected if present.
3. Executes only **the body of the selected branch**. For a `case ... -> expression;` branch, Java evaluates the expression on the right-hand side of the arrow and uses its value as the result.
4. Continues execution where the `switch` result is used (assignment, `return`, method call, etc.).

For example, with `status = 1`, the `switch` expression above produces `"In progress"`. The `case 2` branch does not execute, even though it sits directly below `case 1`.

Arrow labels have **no fall-through** (execution does not fall through from one branch into the next). This is a key characteristic when multiple branches appear next to each other: no `break` is needed to stop them.

The right-hand side of the arrow can be any valid Java expression compatible with the required result type, such as:

```java
case 1 -> 100;                    // Integer constant
case 2 -> basePrice + 20_000;     // Arithmetic expression
case 3 -> message.toUpperCase();  // Method call returning String
```

These three lines only illustrate **different ways to write the right-hand side**; they do not form a standalone `switch` with a single result type. In a concrete `switch`, all results must be compatible with the type required by the usage context.

## 3. Complete, Runnable Java Example

Save the following content into **`Main.java`**. Three methods demonstrate direct results with `String`, `int`, and `boolean`.

```java
public class Main {
    enum Day {
        MONDAY, TUESDAY, WEDNESDAY, THURSDAY,
        FRIDAY, SATURDAY, SUNDAY
    }

    static String shippingStatus(int status) {
        return switch (status) {
            case 0 -> "Pending";
            case 1, 2 -> "In transit";
            case 3 -> "Delivered";
            default -> "Unknown";
        };
    }

    static int shippingFee(String method) {
        return switch (method) {
            case "STANDARD" -> 15_000;
            case "EXPRESS" -> 15_000 + 20_000;
            case "SAME_DAY" -> 15_000 + 50_000;
            default -> throw new IllegalArgumentException(
                "Invalid method: " + method
            );
        };
    }

    static boolean isWeekend(Day day) {
        return switch (day) {
            case SATURDAY, SUNDAY -> true;
            case MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY -> false;
        };
    }

    public static void main(String[] args) {
        System.out.println(shippingStatus(2));
        System.out.println(shippingStatus(9));
        System.out.println(shippingFee("EXPRESS"));
        System.out.println(isWeekend(Day.SUNDAY));
    }
}
```

Use JDK 17 or 21 (this syntax has been standard since Java 14):

```bash
javac -encoding UTF-8 Main.java
java Main
```

**Exact output:**

```text
In transit
Unknown
35000
true
```

**Case-by-case breakdown:**

- `shippingStatus(2)` matches `case 1, 2` and returns the string `"In transit"`. A comma-separated list of values is still **one label** with **one direct result**.
- `shippingStatus(9)` matches no specific branch, so `default` produces `"Unknown"`.
- `shippingFee("EXPRESS")` selects the `15_000 + 20_000` branch; the addition expression evaluates to the integer `35000` and is returned.
- `isWeekend(Day.SUNDAY)` selects the branch whose result is `true`. Because all seven constants of `Day` are listed, this `switch` over an `enum` covers every value and needs no `default`.

In `shippingFee`, the `default -> throw ...;` branch **throws an exception** when an invalid method is encountered. Throwing an exception does not return a normal value, but it is a valid way to exit a `switch` expression. The three valid branches still return `int`.

## 4. Where Can Direct Result Expressions Be Used?

A `switch` expression can appear wherever Java accepts an expression:

**Assigning to a variable:**

```java
int month = 4;
String quarter = switch (month) {
    case 1, 2, 3 -> "Q1";
    case 4, 5, 6 -> "Q2";
    case 7, 8, 9 -> "Q3";
    case 10, 11, 12 -> "Q4";
    default -> "Invalid";
};
System.out.println(quarter); // Q2
```

This is a **code snippet placed inside a method** (such as `main`); it is not a complete Java file.

**Returning directly from a method:**

```java
static String roleName(int roleCode) {
    return switch (roleCode) {
        case 1 -> "Admin";
        case 2 -> "Editor";
        default -> "Guest";
    };
}
```

Here, the `return` statement sits **before `switch`**, returning the result of the entire expression. The right-hand side of each `->` is just a string expression and does not contain `return`.

**Passing as a method argument:**

```java
int priority = 2;
System.out.println(switch (priority) {
    case 1 -> "High";
    case 2 -> "Medium";
    default -> "Low";
});
```

This snippet goes inside a method; the call above prints `Medium`. The `switch` result is passed directly to `System.out.println`.

Branch types must match the context: when a `switch` is assigned to a `String` variable, you cannot return an `int` in one branch and treat it as a `String`. When using `var`, the compiler infers the result type from the branch expressions and Java type inference rules; when you need an explicit API type, declare the target type explicitly.

## 5. When to Use `yield` Instead of a Direct Result?

For a single result, the cleanest syntax is:

```java
static String name(int code) {
    return switch (code) {
        case 1 -> "One";
        case 2 -> "Two";
        default -> "Other";
    };
}
```

When **multiple statements** are needed before producing a result, use a **block** `{ ... }` after the arrow; inside that block, use `yield` to supply the value for the `switch` expression:

```java
static String nameWithPrefix(int code) {
    return switch (code) {
        case 1 -> {
            String prefix = "Number ";
            yield prefix + "one";
        }
        case 2 -> "Number two";
        default -> "Number other";
    };
}
```

- `case 1 -> { ... yield ...; }` contains a multi-statement block and uses `yield` to end the branch with a value.
- `case 2 -> "Number two";` returns a result **directly**, with no block and no `yield`.
- `yield` differs from `return`: `yield` only supplies a value to the `switch` expression, whereas `return` exits the enclosing method.
- Do not write `case 1 -> yield "One";` as a direct-result branch; if you need `yield`, use a block `{ yield "One"; }`.

Thus **`->` is the branch label syntax**, while **`yield` is the statement that produces a result from a block**. They serve two different roles and can be used together.

## 6. Arrow Syntax in `switch` Expressions vs. `switch` Statements

The `case ... ->` label can also be used in a **`switch` statement**. The difference lies in whether the construct produces a **value** or only performs an **action**.

Example of a `switch` statement:

```java
int choice = 1;
switch (choice) {
    case 1 -> System.out.println("Selected one");
    case 2 -> System.out.println("Selected two");
    default -> System.out.println("Invalid");
}
```

This is a snippet placed inside a method. It prints `Selected one`, but the `switch` construct itself **provides no value** to assign. Because it is a statement, it does not need a `;` after `}`.

Example of a `switch` expression:

```java
int choice = 1;
String message = switch (choice) {
    case 1 -> "Selected one";
    case 2 -> "Selected two";
    default -> "Invalid";
};
System.out.println(message);
```

Here, the entire `switch` produces a `String` to assign to `message`. The `;` after `}` ends the variable declaration statement.

**Note:** `System.out.println(...)` returns `void`. Therefore, in a `switch` expression that must yield a `String`, you cannot use `case 1 -> System.out.println("One");` as a value-producing branch. To both log and produce a value, use a block `-> { ...; yield value; }`.

## 7. Exhaustiveness and Handling Invalid Cases

A `switch` **expression** must cover all possible selector values so that execution either **produces a value or throws an exception**. Key rules to remember:

- For `int` or `String`, a `default` branch is usually present to handle unlisted values, because specific labels do not cover every value.
- For an `enum`, `default` may be omitted if the labels cover all constants in the `enum` type. When the set of constants changes, branch completeness must be revisited.
- For a direct-result branch, the value on the right-hand side of `->` must be type-compatible with the overall expression result.
- A `throw` branch is valid when invalid input should be explicitly rejected. Distinguish between cases that need a default value and cases where the data is genuinely invalid.

Note on `null`: when compiling for Java 14/17, if a reference selector such as `String` or an `enum` is `null`, a standard `switch` throws `NullPointerException` before selecting any branch. You can validate input before the `switch` (for example, `Objects.requireNonNull(...)`). Extensions to `switch` in newer Java versions handle `null` separately; do not assume `default` in Java 14/17 handles `null` automatically.

## 8. Common Mistakes

| Syntax or situation | Verdict |
| --- | --- |
| `case 1 -> "One";` | Valid: single branch, single direct string result. |
| `case 1, 2 -> "Group A";` | Valid: multiple constants matching the same result. |
| `case 1 -> value + 1;` | Valid if `value + 1` is a valid expression compatible with the result type. |
| `case 1 -> { yield "One"; }` | Valid: branch block supplies the result via `yield`. |
| `case 1 -> return "One";` | Invalid in a `switch` expression: the right-hand side of `->` does not accept `return` directly. |
| `case 1 -> yield "One";` | Invalid: `yield` is not an expression placed directly in the result position; use a block. |
| `case 1 -> { String text = "One"; }` | Invalid as a `switch` expression branch: the block produces no result; `yield text;` is required. |
| `case 1 -> System.out.println("One");` when `String` is expected | Invalid: the call has type `void`, producing no `String`. |
| `case 1 -> "One"; case 1 -> "Again";` | Invalid: duplicate `case` value declared. |
| `switch` expression over `int` without full coverage and missing `default` | Invalid: does not satisfy expression exhaustiveness. |

The following **intentionally invalid** cases are shown only to recognize compiler errors:

```java
// Invalid: return cannot be placed directly after an -> label
case 1 -> return "One";

// Invalid: yield must appear inside an appropriate block
case 2 -> yield "Two";

// Invalid in a switch expression: block is missing yield
case 3 -> {
    String text = "Three";
}
```

The lines above are error-illustration snippets, not a standalone program.

## 9. Applying This in Real Code

Prefer **`case CONSTANT -> expression;`** when each input value maps to **one clear result**, such as status codes to display labels, service types to fees, or day types to a `boolean` flag. Each branch is easy to inspect independently without worrying about falling through between branches.

When multiple input values share the same result, group them in **one label** separated by commas. When a branch requires multiple steps or logging before returning a value, convert **only that branch** to a block `-> { ... yield result; }`; other simple branches can still use direct results.

Test yourself with the method below (placed inside a Java class):

```java
static String severity(int code) {
    return switch (code) {
        case 0 -> "INFO";
        case 1, 2 -> "WARN";
        case 3 -> "ERROR";
        default -> "UNKNOWN";
    };
}
```

The results are `severity(0) = "INFO"`, `severity(2) = "WARN"`, `severity(3) = "ERROR"`, and `severity(5) = "UNKNOWN"`.

**Remember:** `case ... -> single_expression;` takes the value of the right-hand expression directly as the result of the `switch` expression. This syntax avoids fall-through and needs no `break`; `yield` is only needed when switching to a multi-statement block. Ensure every valid branch returns the right type and that the entire `switch` is exhaustive.