# Control-Transfer Boundaries Across `switch` Expressions (Java 14+)

## Goal

After this lesson, you will be able to explain why a branch of a **switch expression** must produce a value or throw an exception; distinguish `yield` from `break` and `return`; determine the exact targets of `break`, `continue`, `return`, and `yield` in nested constructs; and recognize jumps rejected by the compiler for crossing the boundary of a `switch` expression.

In Java 14, `switch expression` became a standard feature. The rules presented here still apply in modern Java; examples use stable syntax without requiring preview flags.

## 1. What Does "Switch Expression Boundary" Mean?

Consider the code:

```java
int score = switch (level) {
    case 1 -> 10;
    case 2 -> {
        int bonus = 5;
        yield 20 + bonus;
    }
    default -> throw new IllegalArgumentException("level=" + level);
};
```

This is an **expression**: the entire `switch (...) { ... }` participates in computing a value to assign to `score`.

- `case 1 -> 10;` supplies the value `10` directly.
- `case 2 -> { ... yield 20 + bonus; }` runs multiple statements and then supplies the value using `yield`.
- `default -> throw ...;` **produces no value**; it terminates evaluation of the expression by throwing an exception. That is a valid abrupt completion.

**The boundary of the expression** spans from starting evaluation of `switch` until it returns a value or is interrupted by an exception. A control-flow statement inside a branch cannot arbitrarily jump out to a loop, label, or method call **outside** this region, bypassing the obligation to supply the expression's result.

Key point to remember: the rule is not simply "forbid every `break`/`continue`/`return` from appearing inside branch text". The compiler checks the **actual target** of the jump. If the target lies wholly inside the expression, that statement can still be valid.

## 2. Four Control-Transfer Groups and Their Limits

| Statement / form | Control target | When valid inside a `switch expression`? |
| --- | --- | --- |
| `case n -> expression;` | Value of the branch expression | Valid if its type matches the `switch` context |
| `yield expression;` | **Innermost `switch` expression** enclosing `yield` | Valid when it does not jump across a method/constructor/initializer/lambda boundary; the yielded expression cannot have type `void` |
| `throw exception;` | Propagates the exception to a handler | Valid; a branch may throw an exception instead of returning a value |
| `break;` or `break label;` | Target `switch statement` / loop / labeled statement | Valid if the target lies **inside** the `switch expression`; cannot be used to exit the `switch expression` itself |
| `continue;` or `continue label;` | Target `for`/`while`/`do` loop | Valid if the target loop lies **inside** the `switch expression`; cannot continue an enclosing outer loop |
| `return value;` / `return;` | Corresponding method, constructor, or lambda | Invalid if it must jump across the `switch expression` to exit a method; can be valid inside a **nested lambda** when returning only from that lambda |

### Distinguishing normal completion from abrupt completion

A `yield` statement causes the inner statement block to finish via control transfer, **yet causes the overall `switch expression` to complete normally with a value**. A `throw` statement causes the entire expression to complete abruptly, with no value to assign. `break` and `continue` can exit or continue a nested loop or `switch statement`, after which the branch can still proceed to `yield`.

For `case ... -> { ... }` branches, the block must not complete normally without supplying a result. For instance, only logging and reaching the end of the block triggers a compile error; there must be a `yield`, an appropriate `throw`, or a structure that cannot complete normally. Do not misread this as "every branch must always write `yield`": an arrow branch returning an expression directly needs no `yield`.

## 3. Runnable Java Program: Where Are the Control Targets?

The example below uses nested constructs to make each boundary clear. Save it verbatim as **`SwitchBoundaryDemo.java`**.

```java
public final class SwitchBoundaryDemo {
    private SwitchBoundaryDemo() {
    }

    static String describe(int code) {
        return switch (code) {
            case 0 -> "ZERO";

            case 1 -> {
                int sum = 0;
                for (int i = 0; i < 5; i++) {
                    if (i % 2 == 0) {
                        continue; // Only continues the INNER for loop.
                    }
                    if (i == 3) {
                        break;    // Only exits the INNER for loop.
                    }
                    sum += i;
                }
                yield "LOOP=" + sum;
            }

            case 2 -> {
                int inner = switch (code + 1) {
                    case 3 -> {
                        yield 30; // Yields from the INNER switch.
                    }
                    default -> 0;
                };
                yield "NESTED=" + inner; // Yields from the OUTER switch.
            }

            case 3 -> {
                java.util.function.IntSupplier supplier = () -> {
                    return 7; // Returns from the lambda, not the method.
                };
                yield "LAMBDA=" + supplier.getAsInt();
            }

            default -> throw new IllegalArgumentException(
                    "unsupported " + code);
        };
    }

    public static void main(String[] args) {
        for (int code = 0; code <= 3; code++) {
            System.out.println(code + " => " + describe(code));
        }

        try {
            describe(-1);
        } catch (IllegalArgumentException ex) {
            System.out.println("-1 => " + ex.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later (the source uses only features stabilized in Java 14):

```bash
javac --release 14 SwitchBoundaryDemo.java
java SwitchBoundaryDemo
```

**Exact expected stdout:**

```text
0 => ZERO
1 => LOOP=1
2 => NESTED=30
3 => LAMBDA=7
-1 => unsupported -1
```

Case-by-case explanation:

1. **`code=0`:** the arrow branch returns the string directly; `return switch (...)` returns from the method only **after the `switch` expression evaluates to a string**. This `return` sits outside the expression body, so it is valid.
2. **`code=1`:** `continue` skips even `i` values in the `for` loop *nested inside* the branch block; at `i=1`, `1` is added to `sum`; at `i=3`, `break` exits that `for` loop. Then `yield` returns `"LOOP=1"`. No statement jumps across the `switch expression` boundary.
3. **`code=2`:** `yield 30` belongs to the **innermost** `switch` expression. The inner expression returns `30`, assigned to `inner`; `yield "NESTED=" + inner` belongs to the **outer** `switch` expression. There is no mechanism for a `yield` to "skip over" another `switch expression`.
4. **`code=3`:** `return 7` is inside the `IntSupplier` lambda body. It returns from the **lambda invocation**, not from `describe`. Because the target is inside the outer `switch` expression, it is valid; afterward `yield` supplies the result string to the outer expression.
5. **`code=-1`:** the exception exits `switch` evaluation; `main`'s `catch` receives the exception and prints the message. The `default` branch needs no `yield` because it always throws.

When inspecting code, draw a box around **the entire `switch` expression**, then identify the target of each control-flow statement. Spotting the keyword `break` or `return` alone is not enough to conclude there is an error.

## 4. Cases Rejected at Compile Time

All snippets in this section are **intentionally invalid illustrative code**; do not merge them into `SwitchBoundaryDemo.java` to run. Exact compiler error text may vary across `javac` versions; the core issue is the violated language rule.

### 4.1. `return` from a method inside a branch

```java
static int invalidReturn(int code) {
    return switch (code) {
        case 0 -> {
            return 10; // ERROR: would exit invalidReturn
                       // across the switch expression.
        }
        default -> 20;
    };
}
```

`return 10;` targets the `invalidReturn` method, while the `switch` expression encloses `return`. The statement would jump **across** the expression, so it is forbidden. Fix it with `yield 10;` or write `case 0 -> 10;` directly. `return switch (...)` outside the expression body remains valid, as shown in the runnable program in section 3.

### 4.2. `continue` to an enclosing loop

```java
for (int attempt = 0; attempt < 2; attempt++) {
    int result = switch (attempt) {
        case 0 -> {
            continue; // ERROR: would continue the OUTER for loop.
        }
        default -> 10;
    };
    System.out.println(result);
}
```

Here `continue` targets the `for` loop **enclosing** the `switch` expression. It would abort computing `result`, so it is forbidden. If you need to skip the entire iteration, check the condition **before** starting evaluation of the `switch` expression:

```java
for (int attempt = 0; attempt < 2; attempt++) {
    if (attempt == 0) {
        continue; // Valid: outside the switch expression.
    }
    int result = switch (attempt) {
        default -> 10;
    };
    System.out.println(result);
}
```

The fixed code is a **method fragment**; running this loop alone prints a single line `10`.

### 4.3. Labeled `break` to an outer target

```java
outer: {
    int result = switch (code) {
        case 0 -> {
            break outer; // ERROR: the target is outside
                         // the switch expression.
        }
        default -> 10;
    };
    System.out.println(result);
}
```

`break outer;` attempts to exit the block labeled `outer`, which encloses the entire `switch` expression. This is a boundary-crossing transfer and is forbidden, even though `break` has a valid label. Fix it by turning the branch decision into a **value**, then executing `break outer` if truly needed in a statement **outside** the expression.

An unlabeled `break;` also **cannot** "exit a switch expression", because a `switch` expression is not a valid target for `break`. Conversely, a `break` inside a loop or `switch statement` nested **inside** a branch is valid when it exits only that nested construct.

### 4.4. Missing `yield` in a block that can complete normally

```java
static int invalidNoValue(int code) {
    return switch (code) {
        case 0 -> {
            System.out.println("zero");
            // ERROR: this rule block may complete normally.
        }
        default -> 10;
    };
}
```

Execution reached the end of the `case 0` block without a value for the expression. Fix by adding `yield 0;` at the end of the block, or removing the block and using `case 0 -> 0;` if no intermediate statements are needed.

### 4.5. `yield` cannot jump across a lambda

```java
int result = switch (code) {
    case 0 -> {
        java.util.function.IntSupplier supplier = () -> {
            yield 7; // ERROR: yield target is outside the lambda.
        };
        yield supplier.getAsInt();
    }
    default -> 0;
};
```

`yield 7` looks for the `switch` expression outside the lambda as its target; however, the lambda lies in between, so that `yield` statement is forbidden. To return `7` from the lambda, use `return 7;`; then place `yield supplier.getAsInt();` in the branch block outside the lambda (as in section 3). With two nested `switch` expressions, a `yield` targets **the innermost expression**, without "skipping" it to return from the outer one.

## 5. Easy-to-Confuse Points in Nested Constructs

### `switch statement` vs. `switch expression`

Both forms remain supported in Java. In a **switch statement**, an unlabeled `break` can exit that statement; a statement is not required to produce a value. In a **switch expression**, a value must be produced and `break` is not a result-producing mechanism.

This is a **valid snippet placed inside a method**, showing `break` exiting only a `switch statement` nested inside a `switch expression`:

```java
int value = switch (code) {
    case 1 -> {
        int calculated;
        switch (code) { // A switch STATEMENT inside the expression.
            case 1:
                calculated = 100;
                break;   // Exits this inner switch statement only.
            default:
                calculated = -1;
        }
        yield calculated; // Completes the OUTER switch expression.
    }
    default -> 0;
};
```

With `code=1`, `value` becomes `100`. `break` is valid because it **does not leave** the `switch expression`. A `break` that only exits a `for` loop inside a branch works by the exact same rule.

### `yield` vs. `return` and `throw`

- `yield x;` produces **the value of the innermost `switch` expression**; the enclosing method continues executing after the expression finishes, unless the outer statement is `return switch (...)`.
- `return x;` returns from the appropriate method/constructor/lambda; forbidden if its target lies outside an enclosing `switch` expression.
- `throw e;` throws an exception and makes the `switch` expression fail via the exception path. No value is required on a branch that always throws.
- `break` and `continue` manage statement/loop targets; **they do not replace `yield`**.

A `try/finally` block along the execution path still obeys Java rules: `finally` can run when `yield` or `throw` executes. If `finally` itself throws an exception, that exception can override the final outcome. Do not treat `yield` as a way to bypass resource cleanup.

### Workflow for Diagnosing Compile Errors

1. Determine whether the construct is a `switch expression` or `switch statement`; check whether it is being assigned, passed as an argument, or returned as **a value**.
2. Find the control-flow statement causing the error (`break`, `continue`, `return`, `yield`) and identify its **target under Java rules**, not merely by indentation.
3. Check whether any `switch expression` sits **between the statement and its target**. For `yield`, also check lambda/method boundaries and the innermost `switch` expression.
4. If the statement jumps outside the expression, redesign it: first **compute a value or throw an exception**, then decide `return`/`break`/`continue` in the outer scope where the target is valid.
5. If a block lacks a value, add `yield` on the needed path; if only a single expression is needed, prefer `case -> expression` so the code is easy to verify.

## 6. Common Mistakes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "Any `break` inside a branch is an error" | Misunderstands valid `break` inside nested loops / `switch statements` | Look at `break`'s target; targets inside the expression are fine |
| "`break;` can return the expression's result" | No value provided for assignment/return | Use `yield value;` or `case -> value` |
| "`return` in a lambda also returns from the method containing the switch" | Confuses return scope | A lambda's `return` exits only the lambda; the outer method does not return |
| "Use `continue outer` to skip a loop iteration while evaluating switch" | Forbidden if the loop target is outside the expression | Move `continue` outside the expression, or let switch produce a value and handle it afterward |
| "Every branch must write `yield`" | Verbose, error-prone structure | Direct `case -> expression` needs no `yield`; `throw` is a valid exit |
| "`yield` inside a nested switch returns to the outer switch" | Confuses innermost target | Capture the inner expression's result and `yield` separately in the outer expression |
| "No compile error because the method's return type matches" | Still violates control-transfer rules | The error is jumping across the boundary, not just the return type |

## 7. Self-Verifiable Practice Exercises

1. Write `String category(int n)` using `return switch (n)`: `n=0` returns `"ZERO"`, `n=1` runs a `for` loop *inside the branch* and then executes `yield "ONE"`, and all other inputs throw `IllegalArgumentException`. Compile and run with `0,1,2`. For input `2`, catch the exception at the call site.
2. Replace `yield "ONE"` with `return "ONE"` inside the branch block. Predict the **compilation** result, explain the target of `return`, and verify with `javac`. Then restore `yield`.
3. Move the `for` loop from inside the branch to **enclose** the `switch` expression, leaving `continue` inside the branch. Predict which rule is violated. Fix it by moving `continue` outside the `switch expression`.
4. Create nested `switch expression` constructs, each using `yield` for its proper target. Test a `break` inside a loop placed within a branch of the inner expression and confirm it exits only that loop.

A solution is solid when it identifies: **the true target of every statement**, which constructs sit between the statement and its target, **which `switch` expression produces each value**, and what happens when a branch only throws an exception.

## Reference Documentation

- [Java Language Specification, Java SE 25 — `14.15 (`break`), `14.16 (`continue`), `14.17 (`return`), `14.21 (`yield`)](https://docs.oracle.com/javase/specs/jls/se25/jls25.pdf).
- [Oracle — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/17/language/switch-expressions-and-statements.html), guide to `yield` and rejected jump cases. Core syntax was standardized in Java 14 and remains in use in current releases.

**Guiding principle:** a `switch expression` must produce a result to continue evaluation, or finish with an exception; jumps to targets outside it are blocked by the compiler. When the target lies wholly inside (a nested loop, statement, or lambda), the jump can still be valid.