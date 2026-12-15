# Pattern variable scope in if and else branches

Since Java 16, pattern matching for `instanceof` allows declaring a variable directly inside a type check. That variable is called a **pattern variable**. The compiler only allows using the variable in branches where control flow proves the pattern has matched.

In the Java 16 module, pattern matching for `instanceof` is a language improvement still used in modern Java, alongside `record` and the Stream APIs. This lesson focuses on how a pattern variable appears in the `if` branch, the `else` branch, and the code following the conditional statement. The examples use standardized syntax and require no preview features.

## 1. Pattern variable in the `if` branch

With a direct check condition, the pattern variable is in scope within the `if` branch, because this branch is executed only when the pattern matches:

```java
static void printValue(Object value) {
    if (value instanceof String text) {
        // Condition is true, so text is assigned and has type String.
        System.out.println(text.toUpperCase());
    }
}
```

The compiler knows `text` is a `String` inside the `if` body, so `String` methods can be called without casting. An `instanceof` pattern also matches only when the value is non-`null`; therefore, if `value` is `null`, the `if` body does not run.

This scope applies to the entire statement serving as the `if` body, even when the body is a single statement without curly braces:

```java
if (value instanceof String text)
    System.out.println(text.length());
```

In application code, using curly braces usually makes branch boundaries clear and makes it convenient to add more statements.

## 2. Why is the variable not in the `else` branch?

The `else` branch runs when the `if` condition is false. With the condition `value instanceof String text`, a false result means the pattern did not match, so `text` is not assigned and cannot be used in the `else` branch:

```java
static void describe(Object value) {
    if (value instanceof String text) {
        System.out.println("String has " + text.length() + " characters");
    } else {
        System.out.println("Value is not a String");
        // text is not in scope here.
    }
}
```

The `else` branch can be executed when `value` is a number, an object of another type, or `null`. Therefore, the compiler cannot treat the original value as a `String` in this branch.

If you need to process the value in both branches, declare an appropriate pattern variable in each condition or handle the non-matching case separately. Do not use the variable from the true branch in the false branch.

## 3. Inverting the condition to use the variable in the `else` branch

When negating the check, the meanings of the two branches are reversed. With `!(value instanceof String text)`, the `if` branch runs when the pattern does not match; the `else` branch runs when the pattern matches. Consequently, `text` is allowed to be used in the `else` branch:

```java
static void describe(Object value) {
    if (!(value instanceof String text)) {
        System.out.println("Value is not a String");
    } else {
        // Negated condition is false, so the instanceof pattern was true.
        System.out.println("Uppercase string: " + text.toUpperCase());
    }
}
```

You can read the condition step by step:

1. `value instanceof String text` is true when `value` is a non-`null` `String`.
2. The `!` operator inverts that result.
3. The `if` body runs when the type check does not match.
4. The `else` branch runs when the type check matches, so `text` has been assigned.

This is a useful style when you want to handle the error case first and place the main processing in the `else` branch. With a guard clause, you can write this more concisely and continue using the variable after the `if` statement.

## 4. Pattern variable after an `if` statement

The scope of a pattern variable can extend to the statements after `if` if the compiler proves that every execution path that can continue past it has matched the pattern. This commonly happens when the non-matching branch ends with `return` or `throw`.

```java
static void printUpperCase(Object value) {
    if (!(value instanceof String text)) {
        return;
    }

    // Execution can reach here only when the pattern has matched.
    System.out.println(text.toUpperCase());
}
```

If the negated condition is true, the method terminates at `return`. If the program continues to the final statement, the negated condition must be false, meaning `value instanceof String text` was true. Thus, the compiler allows using `text` after the `if` statement.

An equivalent way to write this is to place the invalid-case handling in the `else` branch and terminate that branch:

```java
static int stringLength(Object value) {
    if (value instanceof String text) {
        System.out.println("Received string");
    } else {
        throw new IllegalArgumentException("A String must be passed");
    }

    // The else branch cannot continue; the remaining path proves the pattern matched.
    return text.length();
}
```

Both styles demonstrate the same principle: every path that can reach the statement using `text` must pass through a true pattern outcome.

## 5. When both branches can continue

If both the `if` and `else` branches can complete normally, the pattern variable is not in scope after the `if` statement, because execution can continue from the branch where the pattern did not match.

```java
static void inspect(Object value) {
    if (value instanceof String text) {
        System.out.println(text.length());
    } else {
        System.out.println("Other type");
    }

    // Cannot use text here.
}
```

The `if` branch proves `text` is valid, yet the `else` branch can still reach what follows while the pattern has failed. The compiler must consider all execution paths, not just the branch the author expects to occur most often.

Even without an `else`, terminating the `if` branch does not make the pattern variable available after the statement. The following example does not compile:

```java
static void inspect(Object value) {
    if (value instanceof String text) {
        return;
    }

    // The path continuing here is the case where the pattern did not match.
    System.out.println(text); // Compile error: text is not in scope.
}
```

When the `if` body runs, the method returns. The only path that can reach the final statement is when the condition is false, meaning the pattern did not match. This differs from the guard clause using a negated condition in the previous section.

Compare with the following example:

```java
static void inspect(Object value) {
    if (value instanceof String text) {
        System.out.println(text.length());
    } else {
        System.out.println("Other type");
        return;
    }

    // Only the if branch can reach here, so text is usable.
    System.out.println(text.toUpperCase());
}
```

The difference lies in the `return` inside the `else` branch. That branch cannot reach the final statement, so every path that can reach the point using `text` originates from the `if` branch where the pattern matched.

## 6. Combining conditions with branch scope

When an `if` condition has multiple parts, scope is determined from the outcome of the whole expression. With `&&`, the right-hand side runs only when the left-hand side is true; therefore, the pattern variable can be used on the right-hand side and in the `if` body if the entire condition is true:

```java
static void printNonEmpty(Object value) {
    if (value instanceof String text && !text.isEmpty()) {
        System.out.println(text.strip());
    } else {
        System.out.println("Not a non-empty string");
        // text is not guaranteed to have matched in the else branch.
    }
}
```

In this example, the `else` branch can be executed either because `value` is not a `String`, or because it is an empty string. Therefore, `text` cannot be used in the `else` branch.

Similarly, if the condition is `value instanceof String text || fallback`, the `if` body could run solely because `fallback` is true. The compiler cannot conclude that the pattern matched in every case, so it does not allow using `text` in the `if` body based on that condition.

When you need to use the variable after a compound condition, ensure the branch covering all non-matching cases terminates flow:

```java
static void printNonEmpty(Object value) {
    if (!(value instanceof String text) || text.isEmpty()) {
        return;
    }

    // The condition is false only when text is a String and is not empty.
    System.out.println(text.strip());
}
```

Here, `text` can be used on the right-hand side of `||` because the right-hand side is evaluated only when the negation on the left-hand side is false. After `if`, it remains usable because every case that makes the condition true has terminated with `return`.

## 7. Scope in `else if` branches and nested conditions

Each `else if` branch has its own condition. A condition's pattern variable is present only in places where that condition's outcome proves the pattern has matched:

```java
static void classify(Object value) {
    if (value instanceof String text) {
        System.out.println("String: " + text.strip());
    } else if (value instanceof Integer number) {
        System.out.println("Integer: " + number);
    } else {
        System.out.println("Other type or null");
    }
}
```

In the first branch, `text` is usable because the first condition is true. If the first branch does not run, the program evaluates the next condition; inside the `else if` body, `number` is usable when the `Integer` pattern matches. In the final branch, neither pattern variable is guaranteed to have matched.

Nested conditions follow the same principle:

```java
if (value instanceof String text) {
    if (text.length() > 10) {
        System.out.println("Long string: " + text);
    } else {
        System.out.println("Short string: " + text);
    }
}
```

Both inner branches can use `text`, because the inner `if` statement is executed only after the outer branch has confirmed `value` is a `String`.

## 8. Quick reference table

| Condition syntax | `if` branch | `else` branch | After `if` |
|---|---|---|---|
| `value instanceof String text` without `else` | Usable | No `else` branch | Not usable |
| `!(value instanceof String text)` | Not usable | Usable | Usable if the `if` branch terminates flow |
| `value instanceof String text && test(text)` | Usable | Not guaranteed | Usable if the `else` branch terminates flow |
| `value instanceof String text` with `else { return; }` | Usable | Not usable | Usable |
| `value instanceof String text` with both branches continuing | Usable | Not usable | Not usable |

## 9. How to read compiler errors and apply this

When the compiler reports that a pattern variable cannot be found on a line of code, check three things:

1. Which branch is that location in: the true-condition branch, the `else` branch, or the code after the `if` statement?
2. Does the condition's result truly prove the pattern matched along every path reaching that location?
3. If you want to use the variable after `if`, does the branch allowing the pattern to fail terminate with `return`, `throw`, or another non-continuing control flow?

Prefer placing the type check close to where it is used, using the `else` branch to handle non-matching cases, and using a guard clause when you need to guarantee the rest of the method only receives values of the right type. These patterns help the compiler verify scope clearly and avoid manual casts.

Pattern variables in Java 16 are governed by control flow. The variable appears in the `if` branch when the condition proves the pattern is true, appears in the `else` branch when a negated condition makes the pattern true, and can remain available after `if` when every remaining path has confirmed the pattern matched. This rule remains useful and is preserved in modern Java.
