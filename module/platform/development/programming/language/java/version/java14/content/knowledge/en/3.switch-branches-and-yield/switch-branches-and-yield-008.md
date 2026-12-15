# Distinguishing `yield`, `break`, and `return` in `switch` (Java 14+)

## 1. The Problem to Understand

Starting in Java 14, `switch` can be a **statement** (for control flow) or an **expression** (producing a value). The three keywords `yield`, `break`, and `return` can all transfer execution elsewhere, but **their targets and purposes are completely different**:

- **`yield value;`**: supplies a value to the **innermost enclosing `switch` expression**; evaluation of that `switch` expression finishes with that value. Afterward, the enclosing method can continue running subsequent statements.
- **`break;`**: exits the enclosing **`switch` statement or loop** applicable in the current scope; it does **not** supply a value to a `switch` expression.
- **`return value;` / `return;`**: terminates execution of the enclosing **method or lambda** and returns control to the caller; `return value;` returns the result of the corresponding method/lambda, not of a `switch` expression.

Important: **you cannot use `break` or `return` to jump out of a `switch` expression**. Use `yield` when a branch block must compute and return a value for the `switch` expression. This distinction still applies under the current Java Language Specification.

| Keyword | Control target | Supplies a value? | Typical usage |
| --- | --- | --- | --- |
| `yield expr;` | Innermost `switch` **expression** | Yes; the value of `expr` becomes the `switch` expression value | Multi-statement `case -> { ... }` branch; `case: ... yield ...;` in a `switch` expression |
| `break;` | Innermost eligible `switch` **statement** or `for`/`while`/`do` loop | No | Stop fall-through in a `case:` `switch` statement; exit a loop |
| `break label;` | Enclosing statement labeled `label`, when the jump is valid | No | Exit a labeled loop/block; cannot jump across a `switch` expression |
| `return expr;` | Enclosing method or lambda receiving the result | Yes, if the return type matches | Early return from a method; `return switch (...) { ... };` |
| `return;` | Enclosing `void` method or `void` lambda | No | Early exit from a non-value-returning method |

**Remember with three questions:** "Does this value belong to the `switch` expression?" -> `yield`. "Do I only want to exit a `switch` statement or loop?" -> `break`. "Should the method finish immediately?" -> `return`.

## 2. `yield`: Supplying a Result to a `switch` Expression

### 2.1. Arrow branch returning a value directly

For a `switch` expression using `case ... -> expression`, the expression on the right-hand side of `->` produces the result directly. No `yield` is needed:

```java
int code = 2;
String status = switch (code) {
    case 1 -> "NEW";
    case 2 -> "PROCESSING";
    default -> "UNKNOWN";
};
System.out.println(status); // PROCESSING
```

This is a **`switch` expression** because the entire `switch (...) { ... }` is assigned to `status`.

### 2.2. Block arrow branch requiring `yield`

If you need to declare variables, check conditions, log, or run multiple steps, place the statements inside `{ ... }` and use `yield` to produce the final value:

```java
int code = 2;
String status = switch (code) {
    case 1 -> "NEW";
    case 2 -> {
        int next = code + 1;
        System.out.println("next = " + next);
        yield "NEXT_" + next;
    }
    default -> "UNKNOWN";
};
System.out.println(status);
```

Output:

```text
next = 3
NEXT_3
```

Execution flow: enter `case 2` -> compute `next` -> print `next = 3` -> execute `yield "NEXT_3";` -> entire `switch` expression produces `"NEXT_3"` -> assign to `status` -> **continue executing statements after `switch`**. `yield` does not exit the method.

**Not every branch must write the keyword `yield`:** `-> "NEW"` already supplies a value directly; only block branches or `case:` groups need `yield` when producing a result. A branch ending in `throw` need not produce a value because execution transfers to throwing an exception.

### 2.3. Colon `case:` form of a `switch` expression

When using statement-group syntax with colons inside a **`switch` expression**, `yield` produces the value:

```java
static String priority(int level) {
    return switch (level) {
        case 1:
            yield "HIGH";
        case 2:
            yield "MEDIUM";
        default:
            yield "LOW";
    };
}
```

In this example **`yield`** completes the `switch` expression; the outer **`return`** returns the expression's result to the caller of `priority`. The two keywords serve **two different levels**.

The `case ... ->` form is usually easier to read and prevents accidental fall-through; use `case:` when you have a clear reason and ensure all required paths produce a value or throw an exception.

## 3. `break`: Exiting a `switch` Statement or Loop

### 3.1. `break` in a traditional `switch` statement

```java
static String classify(int code) {
    String result;
    switch (code) {
        case 1:
            result = "ONE";
            break; // Exits only the switch statement
        case 2:
            result = "TWO";
            break;
        default:
            result = "OTHER";
    }
    return "RESULT: " + result;
}
```

When `code == 2`, `break;` transfers control **past the `switch` statement**. `return "RESULT: " + result;` still executes. With `case:` branches, omitting `break` can cause *fall-through* into the next branch when the structure allows it.

### 3.2. Arrow form in a `switch` statement usually needs no `break`

```java
static void printStatus(int code) {
    switch (code) { // switch statement because it is not used as a value
        case 1 -> System.out.println("NEW");
        case 2 -> System.out.println("PROCESSING");
        default -> System.out.println("UNKNOWN");
    }
    System.out.println("AFTER SWITCH");
}
```

With `code == 2`, the program prints `PROCESSING` and then `AFTER SWITCH`. The arrow form executes **a single branch**, so `break` is not needed to stop fall-through. The `->` syntax alone **does not determine whether `switch` is a statement or expression**; look at how the `switch` is used.

### 3.3. `break` inside a loop nested within a `switch` expression remains valid

The rule "do not `break` out of a `switch` expression" does **not** forbid every occurrence of `break` inside its block. If `break` exits an **inner loop** wholly contained inside a branch, the branch can still use `yield` afterward to supply its result:

```java
static int sumUntilTwo(int mode) {
    return switch (mode) {
        case 1 -> {
            int sum = 0;
            for (int i = 0; i < 4; i++) {
                if (i == 2) {
                    break; // Exits for, NOT the switch expression
                }
                sum += i;
            }
            yield sum; // sum = 0 + 1 = 1
        }
        default -> -1;
    };
}
```

`sumUntilTwo(1)` returns `1`. Inside the loop, `break` targets `for`; `yield` targets the `switch` expression. Likewise, `break label;` may not jump to an outer target by **crossing the boundary** of a `switch` expression.

## 4. `return`: Exiting a Method, Not "Yielding" a Branch Value

`return` inside the body of a **`switch` statement** can exit the entire method immediately, even if statements follow the `switch`:

```java
static String classifyEarly(int code) {
    switch (code) {
        case 1:
            return "ONE"; // Exits classifyEarly immediately
        case 2:
            break;        // Exits only the switch statement
        default:
            return "OTHER";
    }
    return "AFTER_SWITCH"; // Reached only if case 2 executes break
}
```

With `classifyEarly(1)`: the result is `ONE`, skipping code after `switch`. With `classifyEarly(2)`: `break` leaves `switch` and the method returns `AFTER_SWITCH`.

### 4.1. `return switch (...) { ... };`: coordinating two result levels

This idiom is common, concise, and **valid since Java 14**:

```java
static String describe(int code) {
    return switch (code) {
        case 1 -> "NEW";
        case 2 -> {
            String value = "PROCESSING";
            yield value;
        }
        default -> "UNKNOWN";
    };
}
```

- `yield value;` only delivers `"PROCESSING"` **out of the `switch` expression**.
- Next, once the `switch` expression has a value, `return` **returns it from the `describe` method**.
- `return` is written **outside** the `switch` expression; do not write `return value;` in place of `yield value;` inside the `case 2` block.

Similarly, when writing `String result = switch (...) { ... };` followed by `return result;`, statements between the assignment and `return` still execute.

### 4.2. `return` inside a `switch` expression branch causes a compile error

The snippet below **intentionally fails to compile**:

```java
// Fragment inside a method returning int:
int result = switch (code) {
    case 1 -> {
        return 100; // ERROR: cannot return out of a switch expression
    }
    default -> 0;
};
```

Inside a `switch` expression, such a `return` tries to transfer control across the expression being evaluated, so the compiler rejects it (e.g., `attempt to return out of a switch expression`). Change it to `yield 100;` if the **branch value** should be 100, or move the decision to return from the method **outside** the `switch` expression.

Compare with a `switch` **statement**: `case 1 -> { return 100; }` can be valid inside a method returning `int`, because it simply exits the method with no `switch` expression being jumped across.

## 5. Complete Program Observing All Three Keywords

Save with the exact name **`YieldBreakReturnDemo.java`**:

```java
public class YieldBreakReturnDemo {
    static String describe(int code) {
        String category = switch (code) {
            case 1 -> "NEW";
            case 2 -> {
                int next = code + 1;
                yield "NEXT_" + next;
            }
            default -> "UNKNOWN";
        };
        return "Category: " + category;
    }

    static String classify(int code) {
        switch (code) {
            case 1:
                return "ONE";
            case 2:
                break;
            default:
                return "OTHER";
        }
        return "AFTER_SWITCH";
    }

    static String fromColon(int code) {
        return switch (code) {
            case 1:
                yield "LOW";
            default:
                yield "OTHER";
        };
    }

    static int loopInExpression(int limit) {
        return switch (limit) {
            case 1 -> {
                int sum = 0;
                for (int i = 0; i < 4; i++) {
                    if (i == 2) break;
                    sum += i;
                }
                yield sum;
            }
            default -> -1;
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(1));
        System.out.println(describe(2));
        System.out.println(classify(2));
        System.out.println(classify(1));
        System.out.println(fromColon(1));
        System.out.println(loopInExpression(1));
    }
}
```

Compile and run with JDK 14 or later; use `--release 14` to verify compatibility with the Java 14 language standard while running on a newer JDK:

```bash
javac --release 14 YieldBreakReturnDemo.java
java YieldBreakReturnDemo
```

Expected output (verified with `javac --release 14`):

```text
Category: NEW
Category: NEXT_3
AFTER_SWITCH
ONE
LOW
1
```

Case-by-case walkthrough:

1. `describe(1)`: `-> "NEW"` supplies the expression value, then the method's `return` prepends the prefix.
2. `describe(2)`: the block calls `yield "NEXT_3"`, the result is assigned to `category`, and the outer `return` exits the method.
3. `classify(2)`: `break` exits only the `switch` statement; execution continues to `return "AFTER_SWITCH";`.
4. `classify(1)`: `return "ONE";` inside the `switch` statement exits the method immediately.
5. `fromColon(1)`: `yield "LOW";` produces the value for the `switch` expression; `return switch (...)` returns that result from the method.
6. `loopInExpression(1)`: `break` exits the inner `for` loop when `i == 2`; after the loop, `yield sum;` produces `1`.

## 6. Common Errors and Fixes

### Error A — Using `break` instead of `yield`

```java
// INVALID: snippet inside a method
int result = switch (code) {
    case 1 -> {
        break; // ERROR: attempt to break out of a switch expression
    }
    default -> 0;
};
```

Fix:

```java
int result = switch (code) {
    case 1 -> {
        yield 10; // Returns value to the switch expression
    }
    default -> 0;
};
```

`break;` carries no value; it cannot substitute for `yield expression;`.

### Error B — Using `return` instead of `yield` in an expression

```java
// INVALID: snippet inside a method returning int
int result = switch (code) {
    case 1 -> { return 10; } // ERROR: return out of a switch expression
    default -> 0;
};
```

Fix with `yield 10;` to finish computing the `switch` expression; use `return switch (...) { ... };` **outside** if the method should immediately return the computed result.

### Error C — Forgetting to supply a value in a branch block

```java
// INVALID: case 1 block can finish without supplying a value
String name = switch (code) {
    case 1 -> {
        System.out.println("Code 1");
    }
    default -> "Other";
};
```

Fix: add `yield "One";` at the end of `case 1`. If there is `if/else` inside the block, every normally completing execution path must be structured to **supply a value or throw an exception**.

```java
String name = switch (code) {
    case 1 -> {
        System.out.println("Code 1");
        yield "One";
    }
    default -> "Other";
};
```

### Error D — Using `yield` where there is only a `switch` statement

```java
// INVALID: this is a switch statement; no switch expression exists to target yield
switch (code) {
    case 1:
        yield "One"; // ERROR: yield outside of switch expression
    default:
        break;
}
```

If you want to **produce a value**, convert the construct to `String name = switch (code) { case 1 -> "One"; default -> "Other"; };`. If you only want to run actions, keep using a `switch` statement with `break` or an appropriate arrow form.

### Error E — Jumping from an expression branch to an outer loop

```java
// INVALID: jumping across a switch expression
outer:
for (int n = 0; n < 3; n++) {
    int value = switch (n) {
        case 1 -> {
            break outer; // ERROR: break target lies outside the switch expression
        }
        default -> n;
    };
    System.out.println(value);
}
```

Fix by having the `switch` expression produce a **signal value**, then execute `break outer;` **after the expression has finished**:

```java
outer:
for (int n = 0; n < 3; n++) {
    boolean shouldStop = switch (n) {
        case 1 -> true;
        default -> false;
    };
    if (shouldStop) break outer;
    System.out.println(n);
}
```

Now `break outer;` no longer crosses any `switch` expression.

## 7. Clarifying Related Edge Cases

### `yield` does not replace `return` in general

`yield` makes sense only when there is a **`switch` expression** as its target, even when nested deeply inside a branch block. `return` returns from a method or lambda. You cannot write `yield` outside a `switch` expression to return from a method.

### Innermost enclosing scope determines the target

- `yield` targets the **innermost** `switch` expression. With nested `switch` expressions, the inner branch can `yield` to the inner expression; if the outer branch is a block needing a value, it needs its own result (e.g., `yield inner + 1;`).
- `break` never targets a `switch` expression. It targets an eligible loop or `switch` **statement**, unless a label specifies a valid enclosing target.
- `return` targets its enclosing method or lambda. Any `switch` expression between the `return` and the exit target renders that jump invalid.

### Type and exhaustiveness requirements of `switch` expressions

A `switch` expression must produce a **value of a context-compatible type** (or complete abruptly, such as by throwing an exception). `yield` must take a **non-`void`** expression; you cannot write `yield;` or `yield doSomethingVoid();`. For `switch` on `int`, `default` is usually added to cover unlisted values; for closed types like `enum`, all cases may be covered without `default`.

Valid example when a branch reports an error instead of producing a value:

```java
static int requirePositive(int code) {
    return switch (code) {
        case 1 -> 100;
        case 2 -> {
            int result = code * 100;
            yield result;
        }
        default -> throw new IllegalArgumentException("Unsupported code");
    };
}
```

`throw` ends execution with an exception without supplying a value; this is a valid choice when input is unsupported. Avoid using `break` or `return` inside expression branches as a substitute for error handling.

### Quick rule of thumb for colons vs. arrows

- `switch` **statement**, `case ...:`: `break` is commonly used to avoid falling through to the next branch.
- `switch` **statement**, `case ... ->`: no fall-through; `break` is generally unnecessary.
- `switch` **expression**, `case ... -> expression`: value comes from the expression to the right of the arrow.
- `switch` **expression**, `case ... -> { ... }` or `case ...:`: use `yield value;` to produce the result along appropriate paths.
- **Regardless of label syntax**, a `return` meant to exit a method must appear in a valid location without jumping across a `switch` expression.

## 8. Self-Assessment Exercises

**Question 1.** In `String s = switch (n) { case 1 -> { /* work */ } default -> "Other"; };`, what statement must be added so the `case 1` branch yields a string result?

**Answer:** `yield "One";` (or simplify the branch to `case 1 -> "One";` if no block is needed).

**Question 2.** Inside a method, `switch (n) { case 1: break; default: return; }` is a `switch` statement. When `n == 1`, does the method exit at `break`?

**Answer:** No; `break` exits only the `switch` statement and the method continues at the next statement. `return;` in `default` is what exits the method, assuming the method has return type `void`.

**Question 3.** Can you write `break;` inside a `for` loop located inside a `case -> { ... yield result; }` branch?

**Answer:** Yes, when `break` exits the **inner loop** and does not jump across the `switch` expression; after the loop, the branch must produce its result appropriately.

**Question 4.** In `return switch (n) { case 1 -> { yield 10; } default -> 0; };`, do `yield 10` and `return` mean the same thing?

**Answer:** No. `yield` completes the `switch` expression with `10`; `return` returns that `10` to the caller of the method.

## Authoritative Documentation (Still Current)

- [Java Language Specification, Java SE 26 — `14.15 `break`, `14.17 `return`, `14.21 `yield`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html): defines control targets and invalid jumps across `switch` expressions.
- [Java Language Specification, Java SE 26 — `15.28 `switch` Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html): how `switch` expressions obtain values from branches and `yield`.
- [Oracle Java 14 — Switch Expressions](https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html): guide to `case ->`, `yield`, block branches, and fall-through prevention rules.