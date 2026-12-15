# Avoiding repeated evaluation of side-effecting source expressions

Pattern matching for `instanceof` was finalized in Java 16. When you write `source() instanceof String text`, Java evaluates the expression `source()` to obtain a value, checks whether that value is a `String`, and, if it matches, assigns the very same tested value to the pattern variable `text`.

This avoids the old idiom of having to invoke the same expression a second time after the type check. If the source expression calls a method with side effects, reads data from a queue, queries mutable state, or fetches data from an external system, calling it again could produce a different result or perform the operation twice. A pattern variable allows checking the type and using the exact value just obtained within the same control flow.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful in modern Java, alongside `record` and the Stream APIs. This lesson focuses on avoiding repeated evaluation of side-effecting source expressions, how to retain a single value for classification across multiple branches, and the limits of pattern variables when an expression is evaluated multiple times. The examples use standardized syntax and require no preview features.

## 1. Each `instanceof` evaluation reads the source value once

In the expression:

```java
if (readNextValue() instanceof String text) {
    System.out.println(text.strip());
}
```

Java calls `readNextValue()` to obtain the value used as the left operand of `instanceof`. The result of that call is type-checked. If the result is a `String`, `text` references the exact string object just retrieved.

The `if` body uses `text`, eliminating the need to call `readNextValue()` again to fetch the data a second time. Pattern matching combines type checking and variable declaration into one expression, preventing checking one value and then fetching a different one.

If `readNextValue()` returns `null`, `instanceof` evaluates to `false`, the `if` body does not run, and `text` is not initialized.

## 2. The problem with calling the source method again

Before pattern matching, code often checked the type and then called the method again to cast:

```java
static void processNextValue() {
    if (readNextValue() instanceof String) {
        String text = (String) readNextValue();
        process(text);
    }
}
```

This snippet calls `readNextValue()` twice if the first call returns a `String`. Two calls are not guaranteed to return the same object or the same value. If the method reads the next element from a queue, the second call may retrieve a different element. If the method updates a counter, writes a log, reads a file, or calls an external service, the side effect also occurs twice.

Pattern matching solves this by reusing the value that was already checked:

```java
static void processNextValue() {
    if (readNextValue() instanceof String text) {
        process(text);
    }
}
```

In this version, `readNextValue()` is called only once per execution of the `if` statement. The variable `text` receives the value from that exact call.

## 3. Why calling again can break logic

A side-effecting source expression does not necessarily return the same result on every call. For example, a method taking the next item from a queue may consume one item per call:

```java
Object readNextValue() {
    return queue.poll();
}
```

Suppose the queue contains two items: the string `"first"` and the number `42`.

```java
if (readNextValue() instanceof String) {
    String text = (String) readNextValue();
    process(text);
}
```

The first call retrieves `"first"` and the type check succeeds. The second call retrieves `42`; casting to `String` causes a `ClassCastException`. The code checked one element yet processed the next element.

With a pattern variable:

```java
if (readNextValue() instanceof String text) {
    process(text);
}
```

The checked element is the exact element processed. There is no second queue read.

## 4. Saving the result when classifying across multiple branches

If you need to inspect the same result across multiple branches, evaluate the source expression once and store it in a local variable:

```java
static void processValue() {
    Object candidate = readNextValue();

    if (candidate instanceof String text) {
        processText(text);
    } else if (candidate instanceof Integer number) {
        processNumber(number);
    } else {
        processUnsupported(candidate);
    }
}
```

`readNextValue()` runs only once. Subsequent conditions check the same `candidate` reference, so all branches classify the same result. This is the right approach when a value can have multiple different types and the program must pick a handling branch.

Do not write the following if the goal is to classify the same result:

```java
if (readNextValue() instanceof String text) {
    processText(text);
} else if (readNextValue() instanceof Integer number) {
    processNumber(number);
}
```

When the first condition is false, the `else if` condition calls `readNextValue()` again. The two branches could be checking two different items. Use a `candidate` variable to ensure all branches work on the same data.

## 5. Using the pattern variable in subsequent conditions instead of calling an accessor again

Data-reading methods are not the only ones that can have side effects. An accessor or getter can also query mutable state, perform expensive calculations, or return a different object on each call.

For example, do not repeat the `profile()` call:

```java
if (user.profile() instanceof Profile profile
        && user.profile().isEnabled()) {
    open(profile);
}
```

The left-hand side calls `user.profile()` to obtain the object and check its type. The right-hand side calls `user.profile()` again. If the getter returns a different object or has side effects, the condition could check one profile yet inspect the state of another profile.

Use the pattern variable for the already-fetched value:

```java
if (user.profile() instanceof Profile profile
        && profile.isEnabled()) {
    open(profile);
}
```

`user.profile()` is called only once. Both `isEnabled()` and `open()` use the same object confirmed by the pattern.

## 6. Combining with `&&` and short-circuiting

The `&&` operator evaluates from left to right and evaluates the right-hand side only when the left-hand side is true. Thus, you can fetch data, confirm its type, and check further on the pattern variable:

```java
if (readNextValue() instanceof String command
        && !command.isBlank()
        && command.startsWith("deploy:")) {
    execute(command.strip());
}
```

Execution sequence:

1. `readNextValue()` is called once during this condition evaluation.
2. If the value is not a `String` or is `null`, the remaining operands are skipped.
3. If it is a `String`, `command` is assigned and usable in the right-hand operands.
4. If the string is blank, Java skips the `startsWith` operand and the `if` body.
5. Only when all conditions are true is `execute(command.strip())` called.

There is no need to call `readNextValue()` again in later operands. Use `command` so all checks apply to the same value.

## 7. Notes on `||` and repeated source expressions

The `||` operator evaluates its right-hand side only when its left-hand side is false. If you write the same source call on both sides, the method can be called twice:

```java
boolean supported = readNextValue() instanceof String
        || readNextValue() instanceof Integer;
```

If the first result is a `String`, the right-hand side does not run. If the first result is not a `String`, the right-hand side calls `readNextValue()` a second time and may receive a different element. When you need to check a single value, save the result first:

```java
Object candidate = readNextValue();
boolean supported = candidate instanceof String
        || candidate instanceof Integer;
```

Or use separate branches if pattern variables are needed to handle each type:

```java
Object candidate = readNextValue();

if (candidate instanceof String text) {
    processText(text);
} else if (candidate instanceof Integer number) {
    processNumber(number);
}
```

Do not try to use a pattern variable declared on the left-hand side of OR on the right-hand side or in the `if` body if the condition's result does not prove the variable matched. Flow scoping rules still apply as in other `instanceof` expressions.

## 8. Distinguishing single evaluation from multiple executions

Pattern matching guarantees that the source expression is evaluated once **per execution of the `instanceof` expression**. That does not mean the source method is called only once in the entire program.

For example, inside a loop:

```java
while (readNextValue() instanceof String text) {
    process(text);
}
```

Each time the `while` condition is checked, `readNextValue()` is called once. The loop can call the method multiple times because the condition is re-evaluated after each iteration. This is often the intended behavior when the method retrieves the next item from a queue.

If you need to read exactly once and then process that value across multiple statements, move the call outside the condition:

```java
Object candidate = readNextValue();

if (candidate instanceof String text) {
    process(text);
    audit(text);
}
```

Here, `readNextValue()` is called only once in the method. Both `process` and `audit` receive the same verified string.

## 9. A pattern variable holds a reference, not a copy of the data

The pattern variable receives the reference returned by the source expression. It does not automatically deep-copy the object:

```java
if (loadBuffer() instanceof StringBuilder buffer) {
    buffer.append(" processed");
}
```

`buffer` references the `StringBuilder` object returned by `loadBuffer()`. Calling `append()` mutates that exact object. Pattern matching avoids having to call `loadBuffer()` again to fetch the object after the type check, but it does not create an immutable snapshot of the object's state.

If an independent copy is needed, you must create the copy using the data type's appropriate API:

```java
if (loadBuffer() instanceof StringBuilder buffer) {
    StringBuilder copy = new StringBuilder(buffer);
    copy.append(" processed");
    save(copy);
}
```

`loadBuffer()` is still called only once in the `instanceof` expression; `copy` is a new object created intentionally.

## 10. Cases requiring saving the result in a local variable

| Need | Appropriate style | Reason |
|---|---|---|
| Check one value and process immediately | `source() instanceof String text` | Source is evaluated once and the matched value is bound to `text`. |
| Classify the same result across multiple branches | `Object value = source();` then check `value` | All branches test the same value. |
| Use the result across multiple statements | Store the result in a local variable | Avoids calling the source method again. |
| Use an accessor in multiple conditions | Bind the accessor result to a pattern variable or local variable | Does not call the getter multiple times and avoids reading different states. |
| Intentionally fetch the next item per iteration | Call source in loop condition | Each iteration is an intentional new read. |
| Need an independent copy | Create a copy after the pattern matches | A pattern variable only holds a reference, not an object clone. |

## 11. Complete example

```java
import java.util.ArrayDeque;
import java.util.Queue;

public class PatternSingleEvaluationDemo {
    private static final Queue<Object> VALUES = new ArrayDeque<>();

    static Object readNextValue() {
        return VALUES.poll();
    }

    static void processText(String text) {
        System.out.println("Text: " + text.strip());
    }

    static void processNumber(Integer number) {
        System.out.println("Number: " + number);
    }

    static void processNextValue() {
        Object candidate = readNextValue();

        if (candidate instanceof String text) {
            processText(text);
        } else if (candidate instanceof Integer number) {
            processNumber(number);
        } else {
            System.out.println("Unsupported value: " + candidate);
        }
    }

    public static void main(String[] args) {
        VALUES.add("first");
        VALUES.add(42);

        processNextValue();
        processNextValue();
    }
}
```

In `processNextValue()`, the queue is read only once per method call. The variable `candidate` holds the result so the `if` and `else if` branches classify the same item. Calling `readNextValue()` directly in each condition could cause the second branch to read the next item instead of the item checked in the first branch.

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check syntax at the Java 16 language level:

```bash
javac --release 16 PatternSingleEvaluationDemo.java
java PatternSingleEvaluationDemo
```

## 12. How to apply this in modern Java code

- Use a pattern variable to check the type and immediately retain the value just returned by a source expression.
- Do not call a side-effecting method again solely to cast a value that was already checked.
- If multiple branches need to process the same result, evaluate the source once into a local variable and test that variable.
- Use the pattern variable in the right-hand operands of `&&` to inspect the exact matched object further.
- Inspect `||` expressions, ternary expressions, and nested conditions to spot source calls repeated in multiple locations.
- Remember that each re-evaluation of a loop condition calls the source expression again; this may be intended behavior or need to be moved outside the loop.
- A pattern variable holds a reference to the object; it does not make a deep copy or guarantee the object will not mutate.

Pattern matching for `instanceof` binds the result of a single evaluation to a variable of the checked type. When a source expression has side effects or can return different results, using a pattern variable or saving the result in a local variable prevents checking one value and processing another. This rule continues to be useful in modern Java.
