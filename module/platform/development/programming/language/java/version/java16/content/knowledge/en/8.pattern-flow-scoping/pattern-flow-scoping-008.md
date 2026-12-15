# Pattern scope in loops and the impact of break

Pattern matching for `instanceof` was finalized in Java 16. When checking a value, you can declare a pattern variable directly inside the condition:

```java
while (value instanceof String text) {
    System.out.println(text.length());
    value = readNextValue();
}
```

The variable `text` is used inside the `while` body because the loop body runs only when the condition is true and the pattern has matched. However, pattern variable scope in loops also depends on how the loop terminates. In particular, `break` can leave a loop before the condition is checked again, preventing the compiler from proving the pattern matched in the code after the loop.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful in modern Java, alongside `record` and the Stream APIs. This lesson focuses on pattern scope in `while`, `for`, and `do-while`, along with the impact of `break` and `continue`. The examples use standardized syntax and require no preview features.

## 1. Pattern variable in a `while` condition

With a positive pattern condition, the pattern variable is in scope inside the loop body:

```java
static void printStrings(Object value) {
    while (value instanceof String text) {
        System.out.println("Length: " + text.length());
        value = readNextValue();
    }
}

static Object readNextValue() {
    return null;
}
```

Java evaluates the condition before each execution of the loop body. If `value` is a `String`, the pattern matches and `text` is created for that iteration. If `value` is not a `String` or is `null`, the condition is false and the loop body is skipped.

The variable `text` is not automatically available after this loop. The loop can terminate when `value instanceof String text` is false; that is precisely the case where the pattern has not matched.

## 2. A negated condition can carry a pattern variable past the loop

A useful idiom is looping while a value does not yet have the desired type:

```java
static void waitForText(Object value) {
    while (!(value instanceof String text)) {
        value = readNextValue();
    }

    // Loop terminated normally when the pattern matched.
    System.out.println(text.strip());
}
```

The condition `!(value instanceof String text)` is true when `value` is not a `String` or is `null`. In that case, the loop body runs to fetch the next value. The loop terminates normally when the condition is false; the condition being false means `value instanceof String text` is true.

Therefore, if execution exits the loop by evaluating the condition to `false`, the compiler can prove `text` matched and allow using the variable after the loop.

This pattern is useful when you need to re-read data, wait for a state, or continue processing until a value of the right type is received. In real-world applications, a retry limit or appropriate stopping mechanism is needed to avoid an infinite loop if the value never meets the requirement.

## 3. `break` can invalidate the post-loop guarantee

`break` exits a loop immediately and skips the next condition check. In a loop with a negated condition, the running loop body represents the case where the pattern has not matched. Therefore, if `break` can exit the loop in that state, code after the loop cannot assume the pattern variable has been created.

```java
static void waitForText(Object value, boolean stop) {
    while (!(value instanceof String text)) {
        if (stop) {
            break;
        }
        value = readNextValue();
    }

    // Compile error: break could exit before value is a String.
    System.out.println(text.strip());
}
```

There are two ways to exit the loop:

- The condition is re-evaluated and becomes `false`: the pattern matched.
- `stop` is `true` and `break` executes: the loop ends even though the pattern has not matched.

Because the second path exists, the compiler cannot guarantee `text` is assigned after the loop. This is an important effect of `break` on flow scoping.

## 4. Use `return` or `throw` if the stop condition cannot continue

If stopping means the method cannot process further, exit the method instead of only exiting the loop:

```java
static void waitForText(Object value, boolean stop) {
    while (!(value instanceof String text)) {
        if (stop) {
            return;
        }
        value = readNextValue();
    }

    System.out.println(text.strip());
}
```

When `stop` is `true`, `return` terminates the method. That path does not reach the statement using `text`. If the method continues after the loop, it can only be because the condition became `false`, meaning the pattern matched.

If failing to receive a string is a business error, you can throw an exception:

```java
static String requireText(Object value, boolean stop) {
    while (!(value instanceof String text)) {
        if (stop) {
            throw new IllegalStateException("No string data received");
        }
        value = readNextValue();
    }

    return text.strip();
}
```

`return` and `throw` terminate the non-matching path, so they do not create a loop exit that continues on to use an unmatched variable.

## 5. How does `continue` differ from `break`?

`continue` skips the rest of the current loop body and proceeds to the next condition check. It does not exit the loop. Therefore, with a negated condition, `continue` does not create a path past the loop when the pattern has not matched:

```java
static void waitForText(Object value) {
    while (!(value instanceof String text)) {
        if (shouldRetry(value)) {
            continue;
        }

        value = readNextValue();
    }

    System.out.println(text.strip());
}

static boolean shouldRetry(Object value) {
    return false;
}
```

When `continue` executes, Java returns to evaluate the `while` condition. The program leaves the loop normally only when the negated condition is false, meaning the pattern matched.

| Statement in loop body | Effect on control flow | Impact on variable after loop |
|---|---|---|
| `continue` | Jumps to the next condition check | Does not create an early exit from the loop. |
| `break` | Exits the loop immediately without rechecking the condition | Can create an exit when the pattern has not matched. |
| `return` | Exits the method | That path does not reach code after the loop. |
| `throw` | Throws an exception | That path does not continue normally after the loop. |

## 6. Pattern scope in `for` loops

With a `for` loop that has a condition, the pattern variable is usable in the body when the condition is true:

```java
static void printTextValues(Object value) {
    for (; value instanceof String text; value = readNextValue()) {
        System.out.println(text.toUpperCase());
    }
}
```

On each iteration, Java evaluates the condition. If the pattern matches, the loop body runs and `text` can be used in the body. When the condition is false, the loop ends; in this example, the pattern did not match on the final check, so `text` cannot be used after the loop.

Similar to `while`, a negated condition allows the pattern to be confirmed when the loop terminates normally:

```java
static void findText(Object value) {
    for (; !(value instanceof String text); value = readNextValue()) {
        // Keep searching for a value of type String.
    }

    System.out.println(text.length());
}
```

The loop exits via a false condition only when `value` is already a `String`. If you add a `break` that can run while the negated condition is still true, `text` will not be guaranteed in the statement after the loop.

## 7. The `do-while` loop evaluates its condition after the body

Unlike `while` and `for`, a `do-while` loop executes its body first and evaluates its condition afterward:

```java
static void readUntilText(Object value) {
    do {
        value = readNextValue();
    } while (!(value instanceof String text));
}
```

The pattern variable `text` is declared in the condition at the end of the loop, so it cannot be used inside the `do` body. The body runs before this condition is evaluated. Short-circuit rules still apply inside the condition expression; for example, if the condition has `&&` or `||`, the pattern variable is usable only in operands where prior results prove the pattern matched.

When reading `do-while` code, pay attention to every exit path. A `break` in the body can leave the loop before the trailing condition is evaluated. Therefore, you cannot rely on the trailing condition to conclude the pattern matched on a `break` exit path.

## 8. `break` affects only the loop it targets

An unlabeled `break` statement exits the nearest enclosing `switch` or loop that can receive a `break`. Thus, not every `break` appearing inside a loop exits the loop that declares the pattern.

For example, a `break` in a nested loop exits only the inner loop:

```java
static void findText(Object value) {
    while (!(value instanceof String text)) {
        for (int i = 0; i < 3; i++) {
            if (shouldStopInnerLoop(i)) {
                break; // Exits only the inner for loop.
            }
        }

        value = readNextValue();
    }

    System.out.println(text.strip());
}

static boolean shouldStopInnerLoop(int index) {
    return index == 1;
}
```

The outer `while` loop continues and its condition is checked again. Because `break` does not exit the `while` loop, it does not create a path that bypasses the final pattern check.

Conversely, a labeled `break` targeting the outer loop can exit the outer loop even while the negated condition is still true:

```java
static void findText(Object value, boolean stop) {
    search: while (!(value instanceof String text)) {
        for (int i = 0; i < 3; i++) {
            if (stop) {
                break search; // Exits the labeled while loop.
            }
        }

        value = readNextValue();
    }

    // Cannot use text: break search can exit when the pattern has not matched.
}
```

When analyzing scope, determine accurately which loop a `break` targets. Only a `break` capable of exiting the relevant loop creates an early exit path that must be considered in code after that loop.

## 9. How to handle exiting a loop early while still needing the data

If business requirements call for exiting a loop with `break` and then continuing to process, re-check the type after the loop with a new pattern:

```java
static void findText(Object value, boolean stop) {
    while (!(value instanceof String)) {
        if (stop) {
            break;
        }
        value = readNextValue();
    }

    if (!(value instanceof String text)) {
        return;
    }

    System.out.println(text.strip());
}
```

Here, `break` can bring execution out of the loop when `value` is not yet a `String`. The second guard clause re-checks the actual value and allows processing to proceed only when the new pattern has matched.

If you want to report an error instead of ignoring the wrong-type case, replace `return` with a `throw` matching the method contract. This makes it explicit that after a `break` exit, the condition must be re-verified before using the data.

## 10. Summary table of scenarios

| Construct | Pattern variable usable in body? | Usable after loop? |
|---|---|---|
| `while (value instanceof String text)` | Yes, when condition is true | No, because the loop can end when the pattern is false. |
| `while (!(value instanceof String text)) { ... }` without a `break` exiting loop | No, body runs when pattern has not matched | Yes, when loop terminates normally due to false condition. |
| `while (!(value instanceof String text)) { break; }` | No | No, because break can exit when pattern is false. |
| `while (!(value instanceof String text)) { continue; }` | No | Yes in terms of flow scoping if no other exit exists; continue returns to check condition. |
| `for (; !(value instanceof String text); ) { ... }` without a `break` exiting loop | No, body runs when pattern has not matched | Yes when terminating normally due to false condition. |
| `do { ... } while (!(value instanceof String text));` | No, condition runs after body | Trailing condition only proves pattern on condition-exit path; break in body can bypass that check. |

## 11. How to apply this in modern Java code

- Put a pattern in a `while` or `for` condition when the loop body should run only after the value matches the type.
- Use a negated condition when you want to loop until a right-type value is received and then process the pattern variable after the loop.
- Before using a pattern variable after a loop, check every `break` that can exit that loop, including labeled `break` statements.
- Use `continue` when you need to retry the condition; it does not leave the loop like `break`.
- If you still need `break` to exit early, re-check the type after the loop with a new pattern.
- With `do-while`, remember the body runs before the condition; a pattern variable declared in the condition cannot be used in the body.

Flow scoping in loops depends on the condition outcome and every exit path from the loop. A loop that terminates normally when a negated condition becomes false can prove the pattern matched. `break` can bypass that check, so analyze the break target accurately or re-check the type before using data after the loop.
