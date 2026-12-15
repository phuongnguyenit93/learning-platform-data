# Using a pattern variable after a branch that cannot complete normally

Pattern matching for `instanceof` was finalized in Java 16. When checking a value, you can declare a pattern variable directly inside the expression:

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

The variable `text` can only be used in places where the compiler proves the type check matched. One important case is using a pattern variable **after an `if` statement**. This is possible when the branch where the pattern has not matched cannot complete normally, for instance when that branch ends with `return` or `throw`.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful alongside `record` and the Stream APIs. This lesson focuses on how the compiler analyzes control flow and conditions so that a pattern variable remains in scope after `if`. The examples use standardized syntax, continue to apply in modern Java, and require no preview features.

## 1. What is normal completion?

A statement **completes normally** when execution reaches the end of the statement and continues to the next statement. A statement **completes abruptly** when execution leaves the statement via another control transfer, for example:

- `return` ends the current method or constructor.
- `throw` throws an exception and transfers control to a matching exception handler.
- `break` and `continue` transfer control out of or to the corresponding loop.

In typical guard clauses, `return` and `throw` are the two direct ways to ensure an invalid branch cannot proceed to the main processing.

The compiler uses control-flow analysis to determine where a pattern variable is definitely matched. If a branch ends with `return` or `throw`, that branch cannot carry an unmatched path to the statement after `if`.

## 2. Ending the non-matching branch with `return`

The most common example is negating the pattern and returning early:

```java
static void printUpperCase(Object value) {
    if (!(value instanceof String text)) {
        return;
    }

    // If execution reaches here, the pattern definitely matched.
    System.out.println(text.toUpperCase());
}
```

The compiler analyzes two possibilities:

1. `value` is not a `String` or is `null`: `instanceof` is false, the negated condition is true, and `return` ends the method.
2. `value` is a `String`: the negated condition is false, the `if` body is skipped, and flow proceeds to the statement after `if`.

Because the only path that can reach `text.toUpperCase()` is the path where the pattern matched, `text` is in scope there. There is no need to cast `(String) value` again.

You can return a default result if the method contract specifies one:

```java
static String normalizeOrDefault(Object value) {
    if (!(value instanceof String text)) {
        return "(no content)";
    }

    return text.strip();
}
```

If the pattern does not match, the method returns immediately. When `text.strip()` executes, the compiler knows `text` has been created.

## 3. Ending the non-matching branch with `throw`

If a method requires the argument to be a `String`, a wrong-type value can be a contract violation. Use `throw` to terminate that branch:

```java
static String requireName(Object value) {
    if (!(value instanceof String name)) {
        throw new IllegalArgumentException("name must be a String");
    }

    return name.strip();
}
```

When the pattern does not match, an exception is thrown and the method does not proceed to `name.strip()`. When the `return` statement executes, `name` is definitely a `String`.

`return` and `throw` carry different business meanings:

- Use `return` when an unsuitable case is allowed to be skipped or has a clear fallback result.
- Use `throw` when the method call fails to satisfy the contract and the caller must handle the error.

The choice of flow-terminating statement must fit the API design. In terms of flow scoping, both prevent the unmatched branch from reaching code that uses the pattern variable.

## 4. Reversing the style: an `else` branch that cannot complete normally

You do not have to put `!` in the condition. You can keep a positive pattern in `if` and terminate the `else` branch:

```java
static String uppercase(Object value) {
    if (value instanceof String text) {
        System.out.println("Received string");
    } else {
        throw new IllegalArgumentException("A String must be passed");
    }

    // The else branch threw an exception; only the if branch can continue.
    return text.toUpperCase();
}
```

Inside the `if` branch, the pattern matched so `text` is used normally. If the pattern does not match, the `else` branch throws an exception and cannot reach the final `return` in the method. Therefore, every path that can reach `text.toUpperCase()` has confirmed the `String` type.

This style is useful when valid-case processing belongs in the `if` branch while the invalid case must be explicitly rejected.

## 5. When a branch cannot complete normally, where can the variable be used?

A pattern variable can be in scope after an `if` statement when every path that can continue past `if` has matched the pattern. It is not enough for just any branch to end with `return` or `throw`; you must check which branch terminates and which branch can still proceed.

| Construct | Paths that can reach after `if` | Can pattern variable be used after `if`? |
|---|---|---|
| `if (!(v instanceof String s)) { return; }` | Only when pattern matches | Yes |
| `if (!(v instanceof String s)) { throw ex; }` | Only when pattern matches | Yes |
| `if (v instanceof String s) { ... } else { throw ex; }` | Only from pattern-matching branch | Yes |
| `if (v instanceof String s) { ... }` | When pattern does not match | No |
| `if (!(v instanceof String s)) { log(v); }` | Possible from non-matching branch | No |

The last example shows calling a logging method that does not terminate flow. After logging, execution can still proceed to the next statement while `s` is uninitialized.

## 6. Why is just calling an error-reporting method not enough?

The compiler does not analyze the body of an arbitrary method to conclude that the call always terminates flow. For example:

```java
static void reportInvalid(Object value) {
    System.err.println("Invalid value: " + value);
}

static void process(Object value) {
    if (!(value instanceof String text)) {
        reportInvalid(value);
        // reportInvalid can return normally.
    }

    // Compile error: text is not guaranteed to have matched.
    System.out.println(text.strip());
}
```

The method name `reportInvalid` creates no guarantee for the compiler. A `void` signature permits the call to complete normally. Even if the current implementation always throws an exception, the compiler does not treat an arbitrary method call as a `throw` statement at the call site.

Place the flow-terminating action directly in the branch:

```java
static void process(Object value) {
    if (!(value instanceof String text)) {
        reportInvalid(value);
        return;
    }

    System.out.println(text.strip());
}
```

Here, `reportInvalid` provides diagnostic information, while `return` ensures the method does not proceed when the pattern has not matched.

## 7. Compound conditions still require examining all paths

A guard clause can check additional business conditions after confirming the type:

```java
static String requireCommand(Object value) {
    if (!(value instanceof String command)
            || command.isBlank()
            || !command.startsWith("run:")) {
        throw new IllegalArgumentException("Invalid command");
    }

    return command.strip();
}
```

The first right-hand operand is evaluated only when the negation is false, meaning the `String command` pattern matched. Subsequent operands are likewise evaluated only if preceding operands are false. If any invalid condition is true, `throw` exits the method. When reaching `return command.strip()`, the compiler knows the pattern matched and all validation checks passed.

The key point is that `command` is usable in the right-hand operands due to evaluation order and usable after `if` because the invalid branch ends with `throw`. You cannot use `command` inside the `if` body of this guard, because that body can execute even when the pattern has not matched.

## 8. What if a branch only terminates in some cases?

A branch is considered unable to complete normally only if every path through that branch completes abruptly. If a sub-condition permits continuing, the compiler must still account for that path.

For example, the following snippet does not guarantee the pattern matched after `if`:

```java
static void process(Object value, boolean strict) {
    if (!(value instanceof String text)) {
        if (strict) {
            throw new IllegalArgumentException("String required");
        }
        System.out.println("Skipping strict check");
    }

    // Compile error: when strict is false, the outer branch still completes normally.
    System.out.println(text.strip());
}
```

When `strict` is `true`, the inner branch throws an exception. But when `strict` is `false`, the program prints a message and continues past `if`, while the pattern has not matched. Because such a path exists, `text` is not guaranteed.

Fix it by terminating every invalid case:

```java
static void process(Object value, boolean strict) {
    if (!(value instanceof String text)) {
        if (strict) {
            throw new IllegalArgumentException("String required");
        }
        return;
    }

    System.out.println(text.strip());
}
```

Now every path entering the non-matching branch ends with `throw` or `return`. Therefore, the final statement executes only when the pattern has matched.

## 9. Handling `null`

`instanceof` returns `false` when the value on the left is `null`. Thus, a guard clause with a pattern automatically handles `null` as well:

```java
static int textLength(Object value) {
    if (!(value instanceof String text)) {
        return 0;
    }

    return text.length();
}
```

If business logic needs to distinguish `null` from a wrong type, you can add a separate guard:

```java
static String requireText(Object value) {
    if (value == null) {
        throw new IllegalArgumentException("Cannot pass null");
    }

    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("Value must be a String");
    }

    return text.strip();
}
```

After the first guard, the compiler still requires the `instanceof` check to confirm the type. Because the second guard throws an exception when the type is wrong, `text` is usable in the `return` statement.

## 10. Complete example

```java
public class PatternAfterAbruptBranchDemo {

    static String normalize(Object value) {
        if (!(value instanceof String text)) {
            throw new IllegalArgumentException("value must be a String");
        }

        if (text.isBlank()) {
            return "(empty)";
        }

        return text.strip();
    }

    static String describe(Object value) {
        if (value instanceof String text) {
            System.out.println("Received string");
        } else {
            throw new IllegalArgumentException("Unsupported type");
        }

        return text.toUpperCase();
    }

    public static void main(String[] args) {
        System.out.println(normalize("  Java 16  "));
        System.out.println(normalize("   "));
        System.out.println(describe("pattern flow"));
    }
}
```

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check syntax at the Java 16 language level:

```bash
javac --release 16 PatternAfterAbruptBranchDemo.java
java PatternAfterAbruptBranchDemo
```

## 11. How to apply this in modern Java code

- Place an `instanceof` check at the start of a method when you want to verify the type before processing data.
- Use `return` if a non-matching case can be ignored or has a fallback result.
- Use `throw` if a wrong-type argument violates the method's contract.
- Ensure every path in the non-matching branch terminates; logging or calling a helper that can return is not enough.
- When combining multiple conditions, analyze the short-circuit order and verify that the pattern variable matched at each point of use.

A pattern variable can be used after `if` when the compiler proves no path from the non-matching case can continue to that location. `return` and `throw` are clear ways to terminate an invalid branch, keeping the main processing flow readable and preserving type safety in Java 16 as well as modern Java.
