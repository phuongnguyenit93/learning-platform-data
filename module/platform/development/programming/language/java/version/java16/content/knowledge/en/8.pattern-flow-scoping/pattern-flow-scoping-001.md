# Flow scoping and how the compiler proves a pattern has matched

Pattern matching for `instanceof` was finalized in Java 16. This syntax allows you to check a type and declare a pattern variable in the same expression:

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

The key point is that `text` can only be used in locations where the compiler can prove that the `instanceof` check succeeded. This way of determining scope is called **flow scoping**. The scope of a pattern variable depends on control flow and whether the expression evaluates to true or false, rather than solely on the nearest pair of curly braces.

This rule continues to apply in modern Java versions. When using pattern matching for `instanceof`, there is no need to enable preview mode or add experimental flags.

In the Java 16 module, pattern matching for `instanceof` is one of the language improvements that remains useful alongside `record` and the Stream APIs. The module also covers JDK packaging, application packaging, and JVM changes; this lesson focuses on how the compiler determines the scope of a pattern variable. The examples below use only standardized syntax and continue to work in modern Java.

## 1. The core rule: a variable exists only when the pattern has matched

In the expression `value instanceof String text`:

- `value` is the value being tested.
- `String` is the type to match.
- `text` is the pattern variable, which receives the tested value and has static type `String`.
- If the expression is true, the compiler knows `value` is a `String` in the branch under consideration and allows using `text`.
- If the expression is false, the variable `text` is not initialized and is not in scope for use.

Example:

```java
static void printLength(Object value) {
    if (value instanceof String text) {
        // This branch only runs when value is a String.
        System.out.println(text.length());
    }

    // Cannot use text here: the condition may have been false.
}
```

The compiler enforces this rule at compile time. If `text` is used where the pattern is not guaranteed to have matched, the program will not compile. As a result, the code does not need a manual cast after checking and cannot accidentally use the pattern variable when the original value has a different type.

## 2. Flow scoping with the `&&` operator

The `&&` operator evaluates its right-hand side if and only if its left-hand side is true. Therefore, if the left-hand side is an `instanceof` pattern, the compiler knows the pattern has matched when it begins evaluating the right-hand side.

```java
static void printLongString(Object value) {
    if (value instanceof String text && text.length() >= 5) {
        System.out.println("Long enough string: " + text);
    }
}
```

Evaluation order:

1. Java evaluates `value instanceof String text`.
2. If the result is false, the right-hand side of `&&` is not evaluated.
3. If the result is true, `text` has been assigned, and Java then evaluates `text.length() >= 5`.
4. When the entire condition is true, `text` remains in scope inside the body of the `if` statement.

This is why a pattern variable can be used immediately on the right-hand side of `&&`, even though it is declared on the left-hand side.

## 3. Why `||` normally does not allow using a pattern variable on the right-hand side

The `||` operator only evaluates its right-hand side when its left-hand side is false. In the standard condition below, when Java evaluates the right-hand side, the pattern has not matched:

```java
if (value instanceof String text || isFallbackAllowed()) {
    // Cannot use text here.
}
```

The entire condition can be true because `isFallbackAllowed()` returns `true`, even when `value` is not a `String`. Consequently, the compiler cannot prove that `text` has been assigned in the `if` body.

However, combining `||` with negation can form a condition where the compiler can prove the pattern has matched:

```java
static void printNonBlank(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return;
    }

    // Here, text is guaranteed to be a String and not blank according to isBlank().
    System.out.println(text.strip());
}
```

There are two points to understand:

- When the right-hand side `text.isBlank()` is evaluated, the left-hand side `!(value instanceof String text)` was false. That proves the inner `instanceof` succeeded, so `text` is usable on the right-hand side.
- If execution continues past the `if` statement, the entire condition must be false. For `A || B`, that happens only when both `A` and `B` are false. Since `A` is the negation of the pattern, `A` being false proves the pattern has matched. The compiler therefore allows using `text` after the `if` statement.

This is a common input validation pattern: reject values of the wrong type or failing criteria early, then process the verified variable in the remainder of the method.

## 4. Negation `!` and `if` / `else` branches

Negation reverses the result the compiler can deduce from a pattern expression. When the condition is `!(value instanceof String text)`, the true branch means the pattern did not match; the `else` branch means the pattern did match.

```java
if (!(value instanceof String text)) {
    System.out.println("Value is not a string");
} else {
    // Pattern matched in the else branch.
    System.out.println(text.toUpperCase());
}
```

Another way to write this is to use a guard clause to terminate the invalid branch early:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("Value must be a string");
    }

    // The non-matching branch threw an exception, so here text is guaranteed valid.
    return text.strip();
}
```

After the `if` statement, the compiler knows execution can continue only when the condition is false. The condition being false means `value instanceof String text` is true, so `text` is in scope for the remainder of the enclosing block.

Conversely, with `if (value instanceof String text)`, `text` is in scope inside the `if` body, where the condition is true. It is not automatically available in the `else` branch, because that branch runs when the pattern does not match.

## 5. Flow scoping in the ternary conditional expression

A pattern variable can also be used in the true branch of the `?:` conditional operator:

```java
static int lengthOrZero(Object value) {
    return value instanceof String text ? text.length() : 0;
}
```

The expression after `?` is evaluated only when the condition is true, so `text` is definitely assigned. The branch after `:` is evaluated when the condition is false and cannot use `text`.

## 6. Pattern variable scope does not propagate through arbitrary inference

Flow scoping is based on the control-flow rules defined by Java. The compiler does not infer a relationship between a separately stored boolean variable and the result of a type check.

```java
boolean isText = value instanceof String text;

if (isText) {
    // Cannot use text here.
}
```

Even though the author knows `isText` was produced by that check, `text` is not in scope inside the `if` body. When only the boolean result is retained, the control-flow connection needed to prove the pattern matched is no longer represented in the condition.

Similarly, a helper method returning `boolean` cannot bring a pattern variable into the caller's scope:

```java
static boolean isString(Object value) {
    return value instanceof String text;
}

static void process(Object value) {
    if (isString(value)) {
        // No pattern variable text is available here.
    }
}
```

If you need to use the value as a `String`, perform pattern matching at the point of use or design the helper method to return a value of the appropriate type. Do not expect the compiler to infer across arbitrary method calls.

## 7. Common rules cheat sheet

| Construct | Where pattern variable can be used | Reason |
|---|---|---|
| `if (value instanceof String text)` | `if` body | The `if` body runs only when the pattern matches. |
| `value instanceof String text && text.isBlank()` | Right-hand side of `&&` | The right-hand side runs only when the left-hand side is true. |
| `value instanceof String text || ...` | Cannot be used on the right-hand side or in the `if` body based on this condition alone | The condition can be true even if the pattern does not match. |
| `!(value instanceof String text) || text.isBlank()` | Right-hand side of `||`; after `if` if the `if` branch terminates flow | The right-hand side runs only when the negation is false; continuing past the guard also proves the pattern matched. |
| `if (!(value instanceof String text)) ... else ...` | `else` branch | The `else` branch runs when the pattern matches. |
| `value instanceof String text ? text.length() : 0` | Branch after `?` | This branch is evaluated only when the condition is true. |

## 8. Complete example

The following example combines an `&&` condition, a guard clause with `||`, and a ternary expression:

```java
public class FlowScopingDemo {

    static void printLongString(Object value) {
        if (value instanceof String text && text.length() >= 5) {
            System.out.println("Long string: " + text);
        }
    }

    static void printNonBlank(Object value) {
        if (!(value instanceof String text) || text.isBlank()) {
            System.out.println("No valid string");
            return;
        }

        System.out.println("Content: " + text.strip());
    }

    static int lengthOrZero(Object value) {
        return value instanceof String text ? text.length() : 0;
    }

    public static void main(String[] args) {
        printLongString("Java pattern matching");
        printLongString(42);

        printNonBlank("  Flow scoping  ");
        printNonBlank("   ");
        printNonBlank(null);

        System.out.println(lengthOrZero("Java"));
        System.out.println(lengthOrZero(100));
    }
}
```

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check syntax at the Java 16 language level, you can run:

```bash
javac --release 16 FlowScopingDemo.java
java FlowScopingDemo
```

## 9. How to apply this when writing code

- Place the `instanceof` check directly where the checked value needs to be used so the compiler can track control flow.
- Use `&&` when subsequent conditions need to access the pattern variable.
- Use negation combined with a guard clause when you want to reject wrong-type or non-conforming values early.
- Read conditions according to the actual evaluation order of `&&` and `||`; do not assume a pattern variable always exists throughout an entire `if` statement.
- When the compiler reports that a pattern variable is not in scope, check whether every path reaching the usage site genuinely proves that the pattern has matched.

Flow scoping makes Java code more concise while preserving static type checking. Understanding the relationship between an expression's true/false outcome, short-circuit operators, and control-flow branches helps you use pattern matching for `instanceof` safely in Java 16 and modern Java versions.
