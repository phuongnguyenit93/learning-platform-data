# `switch` Expressions in Assignments and `return` Statements (Java 14+)

## 1. Goals and Significance

Since Java 14, `switch` expressions have been an official language feature, continuing to work in current Java versions without requiring `--enable-preview`. The key point: the entire `switch (...) { ... }` **evaluates to a single value**. Therefore, you can assign that value directly to a variable or place it directly in a method's `return` statement, instead of declaring an intermediate variable and assigning to it across multiple branches.

After this lesson, you will be able to:
- Write the syntax `T value = switch (...) { ... };` and `return switch (...) { ... };` correctly.
- Use `case ... -> expression;`, group multiple labels with commas, and use `yield` when a branch requires multiple statements.
- Ensure all input values are covered (`exhaustive`) and that every non-throwing branch produces a value compatible with the target type.
- Distinguish `yield` (returning a value from a **switch expression**) from `return` (returning a value from a **method**).

## 2. Structure in an Assignment

~~~java
int level = 2;
String label = switch (level) {
    case 1 -> "Basic";
    case 2, 3 -> "Advanced";
    default -> "Unknown";
};
~~~

This is an illustrative snippet placed **inside a method**. With `level = 2`, the variable `label` receives the string `"Advanced"`.

Reading the structure from the outside in:

1. `String label =` specifies the target variable and the type of value to receive.
2. `switch (level)` evaluates the selector expression (`selector`); Java executes the matching `case` branch.
3. `case 2, 3 -> "Advanced";` matches either of the two values and produces a string result. The `->` arrow **does not fall through** to the next branch.
4. `default -> ...;` provides a result for any other values.
5. The `;` after `}` terminates the **assignment statement**: `};`. Each `-> expression` branch also ends with `;`.

A concise way to read it: **"assign to `label` the result of the `switch` expression"**. When only a value is needed, this form keeps the target variable initialized once and avoids scattering assignments across multiple branches.

## 3. Structure in `return`

If the value is only used as the method's result, it can be returned directly:

~~~java
static String describeLevel(int level) {
    return switch (level) {
        case 1 -> "Basic";
        case 2, 3 -> "Advanced";
        default -> "Unknown";
    };
}
~~~

This is an illustrative **method**, which must be placed inside a Java class to compile. `describeLevel(3)` returns `"Advanced"`.

The execution sequence is: the method enters `switch` → the matching branch produces a value → the `switch` expression evaluates to that value → the `return` statement returns the value to the caller. The result type must be compatible with the method's declared return type, which here is `String`.

**Important distinctions:**

- `return switch (...) { ... };`: `return` is on the **outside**, returning the final result of `switch` to the calling method.
- `case X -> expression;`: `expression` itself is the branch result; you do **not** write `yield`.
- `case X -> { ... yield value; }`: `yield` completes the `switch` expression branch with `value`.
- Do not use `return value;` **inside** a `switch` expression block as a substitute for `yield`; this is a compile error because a `return` cannot jump out of an expression being evaluated.

For example, the following is **invalid**:

~~~java
// Invalid: return placed inside a switch expression branch.
static int incorrect(int code) {
    return switch (code) {
        case 1 -> {
            return 10; // Compile error
        }
        default -> 0;
    };
}
~~~

The **correct** way: write `case 1 -> 10;` if there is only a single expression; or `case 1 -> { yield 10; }` if a statement block is genuinely needed.

## 4. When to Use `yield`?

An arrow branch can contain an expression, a `throw` statement, or a `{ ... }` block. Inside a multi-statement block, `yield` specifies **the value of the entire switch expression**.

~~~java
int items = 3;
int fee = switch ("EXPRESS") {
    case "STANDARD" -> 20_000;
    case "EXPRESS" -> {
        int extra = items >= 3 ? 10_000 : 0;
        yield 35_000 + extra;
    }
    case "PICKUP" -> 0;
    default -> throw new IllegalArgumentException("Invalid method");
};
~~~

Here, the `"EXPRESS"` branch declares a local variable `extra = 10_000` and then executes `yield 45_000;`. The resulting `fee` is `45000`. No `;` is needed after the closing `}` of the **branch block**; semicolons belong at the end of `yield ...;` and at the end of the entire assignment statement `};`.

A `throw` branch is valid even though it produces no value: it terminates by throwing an exception instead of returning a result. This is useful for invalid data. `yield` is not required in a branch that only executes `throw`.

Using the `case ...:` syntax with `yield` is still supported by Java, but for new code you should prefer `->` for clarity and to avoid fall-through across branches.

## 5. Complete Example: Assignment, `return`, `yield`, and `throw`

Save the following complete program as `SwitchExpressionAssignmentReturnDemo.java`. The example uses syntax stable since Java 14 and does not depend on newer `switch` features.

~~~java
public class SwitchExpressionAssignmentReturnDemo {
    enum Delivery { STANDARD, EXPRESS, PICKUP }

    static int shippingFee(String method, int numberOfItems) {
        if (numberOfItems < 1) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        return switch (method) {
            case "STANDARD" -> 20_000;
            case "EXPRESS" -> {
                int extra = numberOfItems >= 3 ? 10_000 : 0;
                yield 35_000 + extra;
            }
            case "PICKUP" -> 0;
            default -> throw new IllegalArgumentException("Invalid method: " + method);
        };
    }

    static String deliveryName(Delivery delivery) {
        return switch (delivery) {
            case STANDARD -> "Standard delivery";
            case EXPRESS -> "Express delivery";
            case PICKUP -> "Store pickup";
        };
    }

    public static void main(String[] args) {
        Delivery selected = Delivery.EXPRESS;
        String description = switch (selected) {
            case STANDARD -> "Regular order";
            case EXPRESS -> "Priority order";
            case PICKUP -> "Self-pickup";
        };
        System.out.println("Assignment: " + description);
        System.out.println("Return: " + shippingFee("EXPRESS", 3));
        System.out.println("Enum: " + deliveryName(Delivery.PICKUP));
    }
}
~~~

Compile and run with JDK 14 or newer:

~~~bash
javac -encoding UTF-8 --release 14 SwitchExpressionAssignmentReturnDemo.java
java SwitchExpressionAssignmentReturnDemo
~~~

`--release 14` targets the Java 14 API/syntax compatibility level when compiling with a suitable JDK; **no** preview flag is needed.

**Exact stdout:**

~~~text
Assignment: Priority order
Return: 45000
Enum: Store pickup
~~~

Explanation of each path:
- In `main`, `selected = EXPRESS`. The `switch` produces `"Priority order"` and **assigns** it to `description`.
- `shippingFee("EXPRESS", 3)` uses `return switch`. The `EXPRESS` branch calculates the `10_000` surcharge and executes `yield 45_000`; the method returns `45000`.
- `deliveryName(PICKUP)` uses `return switch` on an `enum`. All three `enum` constants have branches, so the expression is exhaustive without writing `default`.

The program above has been verified to compile with `javac --release 14` and produce the exact three output lines.

## 6. Mandatory Rules for Assignments and `return`

### 6.1. Must cover all cases (`exhaustive`)

A `switch` **expression** must define a branch for every possible input value; for `int` or `String`, `default` is usually required. If any case is missing, the compiler reports an error. For an `enum`, `default` can be omitted **when all declared enum constants are listed**; adding a new constant later and recompiling forces you to review every `switch` that does not cover it.

~~~java
// Valid when Delivery only has STANDARD, EXPRESS, PICKUP.
String label = switch (Delivery.STANDARD) {
    case STANDARD -> "Standard";
    case EXPRESS -> "Express";
    case PICKUP -> "At counter";
};
~~~

Avoid adding `default` mechanically to an `enum`: if you want the compiler to alert you whenever the set of states changes, list all constants and omit `default`; if business logic genuinely defines a fallback rule for remaining values, document and use `default` appropriately.

### 6.2. Branches must produce a value or throw an exception

Every path that **completes normally** in a branch must yield a value. If a `-> { ... }` block finishes without executing `yield`, the compiler reports an error. A branch may `throw` an exception instead of producing a value, as shown in the `default` branch of `shippingFee`.

~~~java
// Invalid: the case 1 block completes without yielding.
int result = switch (1) {
    case 1 -> {
        int answer = 10;
    }
    default -> 0;
};
~~~

Fix this by adding `yield answer;` inside the block, or removing the block and writing `case 1 -> 10;`.

### 6.3. Result types must be compatible with the target type

In an assignment, the branch expressions must be compatible with the receiving variable's type; in a `return`, they must be compatible with the method's return type. For example, `String text = switch (...) { case ... -> "OK"; ... };` is valid, whereas a branch returning an `int` into a `String` variable causes a type error. With `var`, the compiler infers the type from the branch results; use an explicit type when you want a clear data contract.

### 6.4. `null` and Java version boundaries

In the Java 14 syntax used in `switch` examples on `String` or `enum`, if the selector value is `null`, evaluating `switch` throws `NullPointerException`; `default` is not a `null`-handling branch. Check the input before `switch` if `null` is a possibility that must be handled. Java 21 and later provide `case null` syntax in supported forms; do **not** use that syntax in code that must compile with `--release 14`.

### 6.5. Proper punctuation and not confusing with a `switch` statement

- In `T value = switch (...) { ... };` and `return switch (...) { ... };`, a semicolon is required after the closing brace of the entire expression.
- A `case X -> expr;` branch has a semicolon after `expr`.
- A `case X -> { ... yield value; }` branch has a semicolon after `yield value`, with no semicolon required immediately after the branch's closing `}`.
- A `switch` **statement** executes statements, whereas a `switch` **expression** is used where a value is needed. Sharing the `switch` keyword does not make the two forms identical.

## 7. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Missing value in a branch | A `-> { }` block completes without `yield` | Add `yield result;` on every normally completing path |
| Error `switch expression does not cover all possible input values` | Missing `default` or not all cases listed | Add a default rule or cover all `enum` constants |
| Using `return` inside a branch block | Confusing method return with `switch` expression value | Switch to `yield`, keeping `return` outside `switch` |
| Syntax error after `}` | Missing `;` for the assignment/`return` statement | Write `};` at the end of the whole expression |
| Type error | A branch produces a value incompatible with the target type | Unify the type contract of branch results |
| `null` input throws `NullPointerException` | Assuming `default` handles `null` in Java 14 code | Check for `null` before `switch` |
| Expecting one branch to continue into the next | Confusing `case ... ->` with `case ...:` | With `->`, only the matching branch runs; there is no fall-through |

## 8. Practice Exercise

Create a method `static int priorityScore(String status)` that accepts `"NEW"`, `"IN_PROGRESS"`, or `"DONE"` and **directly returns** `1`, `2`, or `3` respectively. For any other value, throw `IllegalArgumentException`. Write it using a single `return switch`.

**Reference solution (place inside a Java class):**

~~~java
static int priorityScore(String status) {
    return switch (status) {
        case "NEW" -> 1;
        case "IN_PROGRESS" -> 2;
        case "DONE" -> 3;
        default -> throw new IllegalArgumentException("Invalid status: " + status);
    };
}
~~~

You can verify: `priorityScore("IN_PROGRESS")` returns `2`; `priorityScore("UNKNOWN")` throws `IllegalArgumentException`. If the API allows `null`, add a `null`-checking policy before the expression above.

## 9. Takeaways for Real-World Code

Use `variable = switch (...) { ... };` when the value needs to be stored for further use; use `return switch (...) { ... };` when the result is the final value of a method. Prefer `case ... ->` for simple branches, `yield` inside multi-statement blocks, and `throw` for invalid states; ensure exhaustiveness, type compatibility, and handle `null` according to your input contract. These rules are **official** Java 14 syntax and continue to apply in current Java versions.

**Official sources for further reference:**
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361)
- [Oracle Java SE 17 — Switch Expressions](https://docs.oracle.com/en/java/javase/17/language/switch-expressions-and-statements.html)
- [Oracle Java SE 26 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html)
