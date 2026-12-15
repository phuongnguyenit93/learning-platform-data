# Variable scope in the ternary conditional expression

Pattern matching for `instanceof` was finalized in Java 16. This syntax allows checking a type and declaring a pattern variable directly inside an expression. When combined with the ternary conditional operator `?:`, the pattern variable is available only in the branch where the condition's result proves the pattern has matched.

The point to remember is that the ternary operator has two branches: the expression after `?` is evaluated when the condition is true; the expression after `:` is evaluated when the condition is false. Therefore, a pattern variable can appear in either branch depending on how the condition is written, including when the condition is negated.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful alongside `record` and the Stream APIs. This lesson focuses on pattern variable scope in the two branches of `?:`, compound conditions, and nested expressions. The examples use standardized syntax, continue to apply in modern Java, and require no preview features.

## 1. Structure of the ternary conditional operator

The ternary conditional operator has the form:

```java
condition ? expressionWhenTrue : expressionWhenFalse
```

Java evaluates `condition` first, then evaluates only one of the two expressions:

- If the condition is true, Java evaluates the expression after `?`.
- If the condition is false, Java evaluates the expression after `:`.

Simple example:

```java
int score = 85;
String result = score >= 50 ? "Pass" : "Fail";
```

When `score >= 50` is true, `result` receives the value from the branch after `?`. The branch after `:` is not evaluated. Because this is an expression that returns a value, it is commonly used to assign a variable, pass an argument, or return directly from a method.

## 2. Pattern variable in the true branch after `?`

A common case is checking the type in the condition and then using the pattern variable in the true branch:

```java
static String display(Object value) {
    return value instanceof String text
            ? text.strip()
            : "(not a string)";
}
```

In this expression:

1. Java evaluates `value instanceof String text`.
2. If the result is true, the pattern matched and `text` is assigned.
3. Java evaluates `text.strip()` in the branch after `?`.
4. If the result is false, Java evaluates the default string in the branch after `:`; that branch does not need and cannot rely on `text`.

The compiler allows using `text` in the true branch because that branch is evaluated only when the `instanceof` condition is true. No explicit `(String) value` cast is needed.

## 3. Pattern variable in the false branch after `:` when using negation

A pattern variable can also be used in the branch after `:` if the condition is negated:

```java
static String display(Object value) {
    return !(value instanceof String text)
            ? "(not a string)"
            : text.strip();
}
```

Here, the branch after `:` is evaluated when the negated condition is false. That means the original expression `value instanceof String text` is true, so the pattern matched and `text` can be used.

We can read both cases:

- If `value` is not a `String` or is `null`, the `instanceof` expression is false, the negation becomes true; Java picks the branch after `?`.
- If `value` is a `String`, the `instanceof` expression is true, the negation becomes false; Java picks the branch after `:` and `text` has been assigned.

Thus, it is not true that the branch after `:` never has a pattern variable. Scope depends on whether the true or false outcome of the condition proves the pattern has matched.

## 4. Scope cheat sheet for the two branches

| Condition | Branch after `?` (condition true) | Branch after `:` (condition false) |
|---|---|---|
| `value instanceof String text` | `text` usable | `text` not usable |
| `!(value instanceof String text)` | `text` not usable | `text` usable |

General rule: a pattern variable is usable in the branch selected when the condition's result for that branch proves the pattern matched. The `!` operator flips the condition's result, so it also flips the branch in which the pattern variable can be used.

## 5. Combining conditions with `&&`

The ternary operator's condition can contain multiple parts. With `&&`, the right-hand side is evaluated only when the left-hand side is true. Hence, the pattern variable is usable on the right-hand side and in the true branch of the ternary operator:

```java
static String normalize(Object value) {
    return value instanceof String text && !text.isBlank()
            ? text.strip()
            : "(no valid string)";
}
```

If the overall condition is true, both the type check and `!text.isBlank()` are true. Therefore `text` definitely matched in the branch after `?`.

The branch after `:` cannot use `text` in this example. The overall condition can be false because `value` is not a `String`, or because the string is blank. The compiler cannot guarantee the pattern matched across all cases reaching the false branch.

## 6. Combining negation with multiple conditions

You can write the condition to identify invalid cases and then use the branch after `:` for the valid case:

```java
static String commandLabel(Object value) {
    return !(value instanceof String command)
            || command.isBlank()
            || !command.startsWith("run:")
            ? "Invalid command"
            : command.strip();
}
```

The branch after `:` is chosen only when the entire OR expression is false. When `A || B || C` is false, `A`, `B`, and `C` are all false:

1. `!(value instanceof String command)` is false, so the pattern `String command` matched.
2. `command.isBlank()` is false, so the string is not blank.
3. `!command.startsWith("run:")` is false, so the string has the prefix `run:`.

Therefore, `command` is usable in the branch after `:`. In the branch after `?`, `command` cannot be used, because that branch is also chosen when the pattern has not matched.

## 7. Nested ternary expressions

Conditional expressions can be nested. When a pattern matches in an outer condition, the pattern variable remains in scope throughout the true-branch expression, including nested inner branches:

```java
static String describe(Object value) {
    return value instanceof String text
            ? text.isBlank()
                ? "Empty or whitespace-only string"
                : text.strip()
            : "Value is not a String";
}
```

The outer condition confirms `value` is a `String`, so both branches of the inner ternary expression can use `text`. If the outer condition is false, Java selects the final branch and there is no pattern variable `text`.

Nested expressions can be brief, but easily become hard to read when deeply layered. If multiple cases must be handled, consider using `if` / `else if` to make each branch clear:

```java
static String describe(Object value) {
    if (value instanceof String text) {
        if (text.isBlank()) {
            return "Empty or whitespace-only string";
        }
        return text.strip();
    }

    return "Value is not a String";
}
```

## 8. Scope does not extend outside the expression

A pattern variable is available only in the locations determined by flow scoping. It does not become a local variable usable after the ternary expression finishes:

```java
static void printValue(Object value) {
    String result = value instanceof String text
            ? text.strip()
            : "(not a string)";

    System.out.println(result);

    // Cannot use text here: the pattern's scope ended within the expression.
}
```

After the expression, only the separately declared variable `result` remains available. If you need to use the string value across several subsequent statements, assign the expression's result to an appropriately typed variable like `String result`, or use an `if` structure to perform multiple operations inside the pattern branch.

## 9. Handling `null`

`instanceof` returns `false` when its operand is `null`. Therefore, for the expression:

```java
String label = value instanceof String text
        ? text.strip()
        : "(null or not a string)";
```

If `value` is `null`, Java selects the branch after `:`. The branch after `?` is not evaluated, so `text.strip()` is not called on a null value.

If you need to distinguish `null` from an incompatible type, you can use a separate condition:

```java
String label = value == null
        ? "Null value"
        : value instanceof String text
            ? text.strip()
            : "Not a string";
```

In this nested expression, `text` is used only in the true branch of the `instanceof` check. The `value == null` branch is handled first; if the value is non-null but of the wrong type, the last branch is selected.

## 10. Common mistakes

**Using the pattern variable in a branch that does not prove the pattern matched:**

```java
String result = value instanceof String text
        ? "Not using text here"
        : text.strip(); // Compile error
```

The branch after `:` runs only when the `instanceof` check is false, so `text` is not assigned.

**Negating the condition but using the variable in the wrong branch:**

```java
String result = !(value instanceof String text)
        ? text.strip() // Compile error
        : "Not a string";
```

When the negated condition is true, the original pattern is false. The variable `text` is only usable in the branch after `:` of this expression.

**Using the variable after the expression:** a pattern variable is not declared as an independent variable outside the conditional expression. Use the result variable or switch to `if` if multiple statements are needed.

**Nesting too many ternary operators:** the syntax may be valid yet hard to read. Use `if` / `else` when each case requires multiple operations or conditions have multiple levels.

## 11. Complete example

```java
public class PatternConditionalDemo {

    static String display(Object value) {
        return value instanceof String text
                ? text.isBlank()
                    ? "(blank)"
                    : text.strip()
                : "(not a string)";
    }

    static String requireCommandLabel(Object value) {
        return !(value instanceof String command)
                || command.isBlank()
                || !command.startsWith("run:")
                ? "Invalid command"
                : command.strip();
    }

    static String displayWithNegation(Object value) {
        return !(value instanceof String text)
                ? "(not a string)"
                : text.toUpperCase();
    }

    public static void main(String[] args) {
        System.out.println(display("  Java 16  "));
        System.out.println(display("   "));
        System.out.println(display(16));
        System.out.println(display(null));

        System.out.println(requireCommandLabel("run:service-a"));
        System.out.println(requireCommandLabel("stop:service-a"));
        System.out.println(displayWithNegation("pattern matching"));
    }
}
```

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check syntax at the Java 16 language level:

```bash
javac --release 16 PatternConditionalDemo.java
java PatternConditionalDemo
```

## 12. How to apply this in modern Java code

- Place an `instanceof` pattern in a ternary operator's condition when the result needs to be expressed as a single value.
- Use the pattern variable in the branch after `?` when a true condition proves the pattern matched.
- You can use the pattern variable in the branch after `:` when a false condition proves the pattern matched, such as a negated condition `!(value instanceof Type variable)`.
- With `&&` and `||`, consider the outcome of the whole condition, not just an individual operand.
- Do not use the pattern variable after the expression ends; assign the result to a separate variable if further use is needed.
- Switch to `if` / `else` when nested expressions reduce readability.

In the ternary conditional operator, flow scoping ties the pattern variable to the branch chosen by the condition's true or false outcome. Understanding this relationship helps you write concise expressions, avoid manual casts, and preserve type safety in Java 16 as well as modern Java versions.
