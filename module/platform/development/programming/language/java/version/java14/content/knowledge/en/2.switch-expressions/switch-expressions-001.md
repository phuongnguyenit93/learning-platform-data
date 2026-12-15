# Distinguishing `switch` Statements (Performing Actions) from `switch` Expressions (Producing Values) (Java 14+)

## 1. Two Ways to Use `switch` for Two Different Needs

Since Java 14, `switch expression` has been an official language feature. In modern Java, the same `switch` keyword can express:

- **`switch statement`:** selects a branch to **perform an action** such as printing logs, calling a method, updating state, or throwing an exception. The entire `switch` statement itself **does not produce a value** to assign or return.
- **`switch expression`:** selects a branch and **evaluates to a value**. That value can be assigned to a variable, used as a `return` value, or passed directly into a method call.

The distinguishing feature lies in **how the whole construct is used**, not in the `->` token: **both statements and expressions can use `case ... ->`**.

| Criterion | `switch statement` | `switch expression` |
| --- | --- | --- |
| Primary purpose | Execute a processing branch | Compute and provide a result |
| Result of the entire `switch` | No value | Has a value and a data type |
| Typical usage context | Standalone statement in a method body | Right-hand side of an assignment, inside `return`, method argument |
| `case ... ->` | Executes a statement expression, block, or `throw` | Provides a value expression, block with `yield`, or `throw` |
| Case coverage | For a traditional Java 14 `switch`, branches may be omitted | Must cover all valid input values, typically via `default` or all `enum` constants |
| Exiting / returning a result | `case:` style usually uses `break`; `->` style needs no `break` | Expression after `->` is the result; a block uses `yield`, not `break`, to return a result |

**Distinguishing "mutating a variable" from "producing a value":** a statement can still assign to an already-declared variable; that is an *effect of the statements inside*, not a value produced by the entire `switch`.

## 2. Complete Java 14+ Example: Same Input, Two Intents

Create the file **`SwitchDemo.java`**:

```java
public class SwitchDemo {
    enum OrderStatus { NEW, PAID, CANCELLED }

    // Statement: chooses an action to perform.
    static void performAction(OrderStatus status) {
        switch (status) {
            case NEW -> System.out.println("Payment required");
            case PAID -> System.out.println("Processing delivery");
            case CANCELLED -> System.out.println("No further processing");
        }
    }

    // Expression: chooses a value to return.
    static String toLabel(OrderStatus status) {
        return switch (status) {
            case NEW -> "Awaiting payment";
            case PAID -> "Paid";
            case CANCELLED -> "Cancelled";
        };
    }

    public static void main(String[] args) {
        performAction(OrderStatus.PAID);
        System.out.println(toLabel(OrderStatus.CANCELLED));
    }
}
```

Compile and run with JDK 14 or newer:

```bash
javac -encoding UTF-8 SwitchDemo.java
java SwitchDemo
```

Standard output:

```text
Processing delivery
Cancelled
```

Analysis:

1. `performAction(...)` is a `void` method. `switch (status) { ... }` stands alone as a **statement**; the `PAID` branch calls `println` and produces the side effect of printing to the screen. You **cannot** write `String result = switchStatement;` because a statement is not an expression.
2. `toLabel(...)` uses `return switch (status) { ... };`. Each `-> "..."` branch produces a `String`, so the entire `switch` is a **`String` expression**; the method returns that exact value.
3. The `->` arrow appears in **both methods**. With the `->` form, after executing the matching branch, execution does not continue into the next branch (*fall-through*).
4. Because `OrderStatus` is an `enum` and the expression lists all three constants, the expression does not need `default`. If you change the input to `String` with an open set of values, `default` is normally required.

## 3. Comparing Both Approaches on the Same Fee Calculation Logic

Suppose `delivery` receives `"STANDARD"`, `"EXPRESS"`, or `"PICKUP"`.

### Using a statement when controlling an assignment operation

This is an **illustrative snippet placed inside a method body** (where the `delivery` variable is already declared):

```java
int fee;
switch (delivery) {
    case "STANDARD" -> fee = 15;
    case "EXPRESS" -> fee = 35;
    case "PICKUP" -> fee = 0;
    default -> throw new IllegalArgumentException(
            "Invalid delivery type: " + delivery);
}
System.out.println(fee);
```

Here `switch` is a statement: each branch executes the **assignment** `fee = ...`. The final result is read from the external variable `fee`, not from the `switch` itself.

### Using an expression when the goal is to obtain a value

```java
int fee = switch (delivery) {
    case "STANDARD" -> 15;
    case "EXPRESS" -> 35;
    case "PICKUP" -> 0;
    default -> throw new IllegalArgumentException(
            "Invalid delivery type: " + delivery);
};
System.out.println(fee);
```

Here, the entire `switch (...) { ... }` is an expression on the **right-hand side of `=`**. Each valid branch provides an `int` directly. This approach eliminates an intermediate variable assigned in multiple places and lets the reader immediately see that the intent is to **map an input to a result**.

For the defined input values, both snippets compute the same fee. However, a statement can be more appropriate when each branch needs to invoke different tasks and there is no single result to return.

## 4. Accurately Distinguishing `->`, `yield`, `break`, and `return`

### `->` does not automatically turn a statement into an expression

`case PAID -> System.out.println("...");` can appear inside a statement because a method call is a valid *statement expression*. In an expression, `case PAID -> "Paid";` provides a `String` value.

Conversely, the following snippet is **invalid** if written as a standalone `switch statement`:

```java
// Invalid as a switch statement: a standalone string is not a valid statement.
switch (status) {
    case NEW -> "New";
    default -> "Other";
}
```

To obtain a string, place `switch` in an expression context, such as `String label = switch (status) { ... };`.

### When an expression branch needs multiple statements, use `yield`

The following illustrative method calculates a fee based on delivery type and whether it is the weekend:

```java
static int calculateFee(String delivery, boolean weekend) {
    return switch (delivery) {
        case "STANDARD" -> 15;
        case "EXPRESS" -> {
            int surcharge = weekend ? 10 : 0;
            yield 35 + surcharge;
        }
        case "PICKUP" -> 0;
        default -> throw new IllegalArgumentException(
                "Invalid delivery type: " + delivery);
    };
}
```

- With `case "STANDARD" -> 15;`, the expression `15` is already the result; `yield` is **not** needed.
- With `case "EXPRESS" -> { ... }`, the curly braces create a **block** containing multiple statements. `yield 35 + surcharge;` delivers the value to the **enclosing switch expression**, rather than returning directly from the `calculateFee` method.
- `throw` is a branch that terminates by throwing an exception, so neither `yield` nor a normal value is needed.

The `case:` syntax is still supported by Java in a **switch expression**; in that form, `yield` produces the value:

```java
// Illustrative snippet in a context where status of type OrderStatus already exists.
String label = switch (status) {
    case NEW:
        yield "Awaiting payment";
    case PAID:
        yield "Paid";
    case CANCELLED:
        yield "Cancelled";
};
```

`break;` exits a `case:`-style switch statement; **`break;` does not substitute for `yield value;`** in a switch expression. In a switch expression block, every valid execution path must either produce a value or throw an exception; a block that merely logs and finishes will not compile.

`return` returns a result from a **method**. When writing `return switch (...) { ... };`, the order is: the `switch expression` evaluates to a value, and then `return` returns that value from the method.

## 5. Exhaustiveness, Result Types, and Important Limits

**Exhaustiveness (covering every case):** a switch expression must have a branch for every possible value of the selector expression. For `int` or `String` under Java 14 syntax, `default` is typically required. For an `enum`, `default` can be omitted if all constants are listed. If a branch is missing in an expression, the compiler reports an error rather than allowing the expression to complete without a value.

A traditional switch statement in Java 14 may omit cases and simply execute no branch in those situations. That is why it is good practice to explicitly handle `default` or ensure all business cases are covered, even when the compiler does not enforce it. **Note on newer Java versions:** statements using pattern matching or `case null` may have additional exhaustiveness rules; do not assume that *every* switch statement in *every* version is allowed to omit cases.

**Result type:** the expression branches must produce results compatible with the type required by the context. For example, `int fee = switch (...) { ... };` cannot have one branch returning `"free"` of type `String` while other branches return integers without a valid conversion.

**`null`:** in Java 14, if the selector is a reference type such as `String` or an `enum` and receives `null`, `switch` throws `NullPointerException`; `default` does not automatically handle `null`. Check the input before `switch` if `null` can occur. Java 21 and later support `case null` in appropriate contexts, but the distinction between statement and expression remains unchanged.

**Side effects:** a switch expression **can still** call methods or write logs inside a block. The name "expression" only states that the entire `switch` produces a value, not that its branches are pure functions without side effects.

## 6. Common Mistakes and How to Avoid Them

| Mistake | Why it is wrong / risky | How to fix |
| --- | --- | --- |
| Seeing `->` and assuming it is a switch expression | `->` is used for both statements and expressions | Check whether the entire `switch` stands alone or is assigned, returned, or passed as an argument |
| Using `break;` to "return a result" in an expression | `break` does not carry a switch expression value | Use an expression after `->` or `yield value;` inside a block |
| Having an expression block that only performs an action | The block can complete without providing a result | Add `yield` for paths returning a value, or `throw` for error branches |
| Omitting `default` in an expression handling `String` | Does not guarantee all values are covered | Add a meaningful `default` or throw an exception |
| Mixing incompatible result types | Cannot infer or convert to the required expression type | Choose a consistent result type or convert explicitly |
| Assuming `default` catches `null` in Java 14 | `null` has separate rules and causes `NullPointerException` | Check for `null` beforehand, or use syntax supported in newer Java versions |
| Forgetting `break` in a `case:`-style statement | Can cause unintended *fall-through* | Prefer `case ... ->` when fall-through is not intentionally needed |

`case:`-style branches remain valid Java syntax and may be encountered in maintained codebases. To avoid accidental fall-through bugs in new code, generally prefer `case ... ->`, and then choose **statement or expression** according to the actual intent.

## 7. Quick Decision Rules When Designing Code

- **Is the question "What needs to be done when this state occurs?"** → Prefer a **switch statement**. Example: sending a notification, logging, invoking a corresponding task.
- **Is the question "Given this input, what is the result?"** → Prefer a **switch expression**. Example: mapping a status to a label, calculating a fee, selecting a strategy, or returning a classification code.
- **Need multiple statements before producing a result?** → You can still use a **switch expression** with a block and `yield`.
- **No unified result value?** → A statement is usually clearer; do not force branches to produce dummy values just to use an expression.

**Self-check:** (1) `switch` in `performAction` in the main example is a statement even though it uses `->`; (2) `switch` in `toLabel` is an expression because the whole construct becomes the value returned by `return`; (3) if an expression branch must compute a surcharge before returning a number, use a block and `yield`. Mastering these three points lets you choose syntax based on code intent rather than guessing from the shape of the `case` labels.

### Official References

- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): standardized feature since Java 14.
- [Oracle Java Language Updates — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/25/language/switch-expressions-statements.html): statement/expression syntax, `yield`, exhaustiveness, and rules that continue to apply in modern Java.
