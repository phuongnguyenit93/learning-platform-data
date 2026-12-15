# The Rule That Every Normal Path Must Produce a Result in a `switch` Expression (Java 14)

## 1. The Model to Understand

When using `switch` as an **expression** (a switch expression), Java needs a value to complete an assignment, a `return` expression, or a method call argument. For example:

```java
int day = 2;
String label = switch (day) {
    case 1 -> "Monday";
    case 2 -> "Tuesday";
    default -> "Another day";
};
```

This feature was standardized in Java 14 and **continues to be used in modern Java versions**. The central rule is: **when evaluation of a `switch` expression completes normally, it must have a value**. A selected branch cannot run to the end of its block and exit without producing a value.

There are two valid ways to leave a branch:

- **Return a result to the `switch` expression:** a direct expression after `->` or a `yield value;` statement inside a block.
- **Throw an exception:** `throw` completes abruptly; that evaluation has no value to return.

In specification terminology, `case ... -> { ... }` is a **switch rule block**. This kind of block **must not be able to complete normally** (cannot complete normally). That is how Java detects a path missing `yield` before the program runs.

## 2. What Does "Complete Normally" Mean?

According to the Java Language Specification (JLS):

- **Normal completion:** a statement or block finishes all its steps and ends without transferring control. For instance, `{ System.out.println("done"); }` can reach the closing `}` and complete normally.
- **Abrupt completion:** control is transferred by `throw`, `yield`, `return`, or another control-flow statement depending on position.
- **`yield` has a special nuance:** the `yield value;` statement itself completes abruptly because it transfers control out of the branch. Yet the `switch` expression enclosing it **completes normally with that exact value**. These two descriptions do not contradict each other.

Branch forms used in a `switch` expression:

| Branch syntax | Result-producing mechanism | Needs `yield`? |
| --- | --- | --- |
| `case 1 -> "one";` | The expression `"one"` is the returned value | No |
| `case 2 -> { yield "two"; }` | `yield` delivers the value out of the block | Yes |
| `default -> throw new IllegalArgumentException();` | Throws an exception; no result for that evaluation | No |

If a block only prints, assigns variables, logs, or calls `void` methods, those actions **do not automatically become the value** of the `switch` expression. That is why Java reports an error whenever a block can reach `}` without executing `yield` or `throw`.

## 3. Rules for Checking Every Path Through a Branch Block

### 3.1. Invalid: only one branch of an `if` has `yield`

This is an **illustrative compile-error snippet**, not a standalone program:

```java
int n = -4;
String result = switch (n) {
    case 0 -> "zero";
    default -> {
        if (n > 0) {
            yield "positive";
        }
        // When n is negative, the block ends without a value.
    }
};
```

The `default` branch has a `yield`, but that is **not enough**. When `n > 0` is false, execution can reach the end of the block. The compiler catches this path before runtime.

### 3.2. Valid: `if/else` covers both exits

```java
String result = switch (n) {
    case 0 -> "zero";
    default -> {
        if (n > 0) {
            yield "positive";
        } else {
            yield "negative";
        }
    }
};
```

If the condition is true, the first branch `yield`s; if false, the second branch `yield`s. No path remains that exits the block without a result.

### 3.3. Valid: prepare data in branches, `yield` once

```java
String result = switch (n) {
    case 0 -> "zero";
    default -> {
        String text;
        if (n > 0) {
            text = "positive";
        } else {
            text = "negative";
        }
        yield text;
    }
};
```

Every path reaches `yield text;`. Java also checks separately that `text` is definitely assigned when used.

### 3.4. Valid: a non-returning path may `throw`

```java
String result = switch (n) {
    case 0 -> "zero";
    default -> {
        if (n < 0) {
            throw new IllegalArgumentException("n must be >= 0");
        }
        yield "positive";
    }
};
```

For `n < 0`, the program throws an exception. For `n > 0`, the program produces a result. No path silently falls off the end of the block.

### 3.5. Invalid: only performing side effects

```java
String result = switch (n) {
    case 0 -> "zero";
    default -> {
        System.out.println("Processed n");
        // Neither yield nor throw.
    }
};
```

`println` only causes a side effect; the `switch` expression still lacks a value. To produce a value, add `yield "processed";`; if only actions are needed, use a `switch` statement instead.

**How to read code:** for every branch block, trace all `if/else` choices. Any path that can reach the final `}` without being stopped by `yield`/`throw` is an error.

## 4. Runnable Java Example: Direct Branches, `yield`, and `throw`

Save the entire program below as **`SwitchYieldPaths.java`**:

```java
public class SwitchYieldPaths {

    static String classify(int score) {
        return switch (score) {
            case 0 -> "zero";

            case 1, 2 -> {
                if (score == 1) {
                    yield "one";
                }
                yield "two";
            }

            default -> {
                if (score < 0) {
                    throw new IllegalArgumentException(
                        "negative value: " + score
                    );
                }
                yield "greater than two";
            }
        };
    }

    public static void main(String[] args) {
        System.out.println(classify(0));
        System.out.println(classify(1));
        System.out.println(classify(2));
        System.out.println(classify(7));

        try {
            System.out.println(classify(-2));
        } catch (IllegalArgumentException exception) {
            System.out.println("Error: " + exception.getMessage());
        }
    }
}
```

Compile with JDK 17+ supporting `--release 14` and run:

```bash
javac --release 14 SwitchYieldPaths.java
java SwitchYieldPaths
```

Output:

```text
zero
one
two
greater than two
Error: negative value: -2
```

Path-by-path analysis:

1. `score = 0`: `case 0 -> "zero"` returns the result of the direct expression.
2. `score = 1`: enters `case 1, 2`; condition is true, so `yield "one"`.
3. `score = 2`: condition is false; continues to `yield "two"`.
4. `score = 7`: enters `default`; throw condition is false; reaches `yield "greater than two"`.
5. `score = -2`: enters `default`; `throw` executes, `classify` does not return a string; the outer `catch` block prints the error message.

Every path has a clear endpoint: receiving a value or throwing an exception. This construct is Java 14-compatible and requires no preview flags or extra libraries.

## 5. Valid Paths Differ From Value Exhaustiveness

Two independent rules must both be satisfied:

**Rule A — Exhaustiveness (value coverage):** every possible value of the selector must correspond to at least one `case`/`default` label. For `int` or `String` in Java 14, a `switch` expression requires `default`. For an `enum`, listing all enum constants makes `default` optional. Modern Java versions expand labels and selector types, yet still require a `switch` expression to be exhaustive.

**Rule B — Never leave a branch block without a result:** once a branch is chosen, its block must not have a path that completes normally without `yield` or `throw`.

The following example **has `default` so it covers `int`**, yet still fails because one path in `default` lacks a result:

```java
int number = 5;
String description = switch (number) {
    case 0 -> "zero";
    default -> {
        if (number > 10) {
            yield "large";
        }
        // number <= 10: can reach the end of the block.
    }
};
```

Conversely, writing `yield` in all existing branches does not fix a missing label needed to cover a selector type.

There is an additional specification rule to know: a `switch` expression must have **at least one result expression**. If every branch only `throw`s and there is no expression branch or `yield` anywhere, the expression does not satisfy this Java 14 requirement. If you only need to throw errors, restructure the control flow so it does not have to be a value-producing expression.

## 6. Distinguishing `yield`, `return`, `break`, and `throw`

| Statement | Meaning | Is it a way to return a value for a `switch` expression? |
| --- | --- | --- |
| `yield value;` | Terminates the branch and delivers `value` to the innermost enclosing `switch` expression | **Yes** |
| `return value;` | Returns from the enclosing method | **No**; cannot jump out across a `switch` expression |
| `break;` | Exits a loop or `switch` statement depending on context | **No**; cannot replace `yield` |
| `throw exception;` | Throws an exception, completing abruptly | Valid, but produces no value |
| `System.out.println(...);` | Performs a side effect, then continues | No |

Do not use `return` instead of `yield` inside a `case -> { ... }` block of a `switch` expression. Java does not allow a control-transfer statement to jump across a `switch` expression like that. Likewise, do not use `break` to "exit a branch and return a value".

`yield` requires a **value-bearing** expression: `yield;` is invalid and `yield aVoidMethod();` is also invalid because the expression has type `void`. If you write `String value = switch (...) { ... };`, the result expressions must be compatible with `String`. This type check is separate from path checking.

A `yield` targets the innermost enclosing `switch` expression. It cannot jump out of a nested lambda, method, or constructor to affect an outer `switch`.

## 7. Practical Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Branch has `if (condition) yield value;` with no `else` | When condition is false, the block can complete normally | Add `else`, a trailing `yield`, or `throw` if invalid |
| Branch calls `println` or a `void` method and ends | Side effects produce no value for the `switch` expression | Add `yield` or use a `switch` statement |
| Has `default` but still fails to compile | Covering the selector does not mean every path yields a value | Check each path through the branch block individually |
| Writing `yield result;` followed by more statements on the same path | Subsequent code is unreachable | Move actions before `yield` |
| Using `return` inside a branch block to "return the result" | Control transfer targets the wrong construct | Replace with `yield` |
| Mixing `String` results with results incompatible with the target type | Result expression types are inconsistent with context | Choose a consistent result type or convert intentionally |
| Ignoring throwing branches | Mistakenly assuming every branch must `yield` | `throw` is a valid exit without producing a value |
| Block has complex conditionals and loops | Hard to prove every path ends properly | Extract logic into a method or clarify `yield`/`throw` exits |

When using `try/catch` inside a branch, still trace every reachable path, including when an exception is caught and the `catch` block continues normally. Do not assume that having `throw` somewhere guarantees the branch cannot reach the end of the block.

## 8. Self-Check With Answers

**Question 1.** Is the following valid when `n` is an `int`?

```java
String answer = switch (n) {
    case 0 -> "zero";
    default -> {
        if (n > 0) {
            yield "positive";
        }
        throw new IllegalArgumentException("negative");
    }
};
```

**Answer:** Yes. `n == 0` returns `"zero"`; `n > 0` returns `"positive"`; `n < 0` throws an exception. No path lacks a result.

**Question 2.** What if `default` above is replaced with this block?

```java
default -> {
    if (n > 0) {
        yield "positive";
    }
    System.out.println("negative");
}
```

**Answer:** Invalid. When `n < 0`, the print statement finishes and the block completes normally without returning a value. Replace the print with `yield "negative";` or `throw` depending on requirements.

**Question 3.** Does `case 0 -> "zero";` need `yield`? **No.** The value of the expression to the right of `->` is already the branch result.

**Question 4.** Must every branch contain `yield`? **No.** Direct-expression branches and `throw` branches are both valid. The exact rule is that **no branch block may be able to complete normally without producing a result**.

## 9. Summary and References

- A normally completing `switch` expression **must have a value**; a case that throws an exception does not need a value.
- A `case ... -> { ... }` block must not have a path that reaches the end of the block without `yield` or `throw`.
- `yield` delivers a value to the **`switch` expression**, while `return` is for the **method**.
- **Selector exhaustiveness** and **every path producing a result** are two separate requirements.
- These rules were standardized in Java 14 and remain essential in modern Java programming.

Official documentation:

- [JLS Java SE 14 `15.28.1 — The Switch Block of a switch Expression](https://docs.oracle.com/javase/specs/jls/se14/html/jls-15.html#jls-15.28.1).
- [JLS Java SE 14 `14.21 — The yield Statement](https://docs.oracle.com/javase/specs/jls/se14/html/jls-14.html#jls-14.21).
- [Oracle Java 21 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/21/language/switch-expressions-and-statements.html).