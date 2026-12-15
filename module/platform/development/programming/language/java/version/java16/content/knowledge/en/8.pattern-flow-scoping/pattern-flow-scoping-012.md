# Compile-time verification of boolean expressions after refactoring patterns

Pattern matching for `instanceof` was finalized in Java 16. This syntax both checks the runtime type and declares a pattern variable, and the compiler determines variable scope based on the true/false result of boolean expressions. Consequently, when refactoring conditions, changing the position of `&&`, `||`, `!`, or extracting a condition into a boolean variable can alter where a pattern variable is allowed to be used.

A boolean expression may still return the same result after refactoring yet no longer preserve the control-flow information the compiler needs to confirm the pattern matched. Therefore, after changing a condition containing a pattern, you need to recompile to verify flow scoping, and then test runtime behavior.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful in modern Java, alongside `record` and the Stream APIs. This lesson guides you through verifying `&&`, `||`, `!`, ternary operators, and guard clauses after refactoring; distinguishing scope errors from behavioral bugs; and using `javac --release 16` to confirm Java 16 compatibility. The examples use standardized syntax and require no preview features.

## 1. Why recompile after refactoring a condition?

The compiler checks more than whether an expression has type `boolean`. With pattern matching, the compiler also tracks paths along which a pattern is definitely matched. Example:

```java
static void printText(Object value) {
    if (value instanceof String text && !text.isBlank()) {
        System.out.println(text.strip());
    }
}
```

The right-hand side of `&&` is evaluated only when the left-hand side is true. Thus, when Java calls `text.isBlank()`, the pattern `value instanceof String text` has matched. The `if` body also runs only when the entire condition is true, so `text` is present inside the body.

If refactoring a condition breaks that relationship, the compiler will reject usages of the variable that are no longer guaranteed. Recompiling catches the issue immediately after the change, instead of waiting for a rare runtime branch to expose an error.

## 2. Checking the `&&` case

With `&&`, the right-hand side runs only when the left-hand side is true. This is the common construct for checking a type first and then inspecting the data further:

```java
static void validateText(Object value) {
    if (value instanceof String text
            && !text.isBlank()
            && text.length() <= 40) {
        System.out.println("Valid: " + text.strip());
    }
}
```

When refactoring, keep the pattern check on the left-hand side of the `&&` chain if subsequent operands need to use the variable:

```java
static boolean isAcceptable(String text) {
    return !text.isBlank() && text.length() <= 40;
}

static void validateText(Object value) {
    if (value instanceof String text && isAcceptable(text)) {
        System.out.println(text.strip());
    }
}
```

In this version, the helper method takes a parameter of type `String`. The pattern is confirmed before calling `isAcceptable(text)`, so both the helper call and the `if` body can use `text`.

Do not separate the type check from the expression in a way that causes the compiler to lose the link to the pattern variable. The next section demonstrates that case.

## 3. Refactoring to a boolean variable does not carry pattern binding

The following snippet does not compile:

```java
static void printText(Object value) {
    boolean isText = value instanceof String text;

    if (isText) {
        System.out.println(text); // Compile error: text is not in scope.
    }
}
```

The variable `isText` stores only the `true` or `false` result. It does not store the `String` object and does not preserve the control-flow link between the boolean result and the pattern variable `text`. Upon entering the `if (isText)` body, the compiler cannot prove `text` matched.

Keeping the pattern directly in the condition where the variable is used is the simple fix:

```java
static void printText(Object value) {
    if (value instanceof String text) {
        System.out.println(text);
    }
}
```

If you need to reuse the check target across multiple places, store the source value in an appropriately typed variable and perform pattern matching where the checked variable is needed:

```java
static void process(Object input) {
    Object candidate = input;

    if (candidate instanceof String text) {
        System.out.println(text.strip());
    }

    if (candidate instanceof Integer number) {
        System.out.println(number + 1);
    }
}
```

Both conditions check the same `candidate`, while each pattern variable is used only within the scope determined by the compiler for its corresponding condition.

## 4. Refactoring `||` conditions and checking both branches

With `||`, the right-hand side is evaluated only when the left-hand side is false. Therefore, a positive pattern on the left-hand side cannot be used on the right-hand side:

```java
static void check(Object value) {
    if (value instanceof String text || text.isBlank()) {
        // Compile error: the right-hand side runs only when the pattern has not matched.
        System.out.println(text);
    }
}
```

The `if` body cannot use `text` either, because the condition can be true due to the right-hand side even when the pattern did not match.

A valid case is negating the pattern on the left-hand side:

```java
static void printNonBlank(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return;
    }

    System.out.println(text.strip());
}
```

When the right-hand side `text.isBlank()` is evaluated, the negated left-hand side was false; thus the original pattern matched. After `if`, the OR condition is false only when both operands are false, so `text` is definitely a non-blank `String`. The invalid branch ends with `return`, so the compiler permits using `text` afterward.

When refactoring this expression, check three locations separately: the right-hand side of OR, the `if` body, and the statement after `if`. A variable may be usable on the right-hand side yet not usable inside the `if` body.

## 5. Parentheses change the provable scope

Not only changing operators, moving parentheses can also change both boolean meaning and pattern scope:

```java
static void process(Object value, boolean fallback) {
    if (value instanceof String text
            && (text.length() > 3 || fallback)) {
        System.out.println(text.strip());
    }
}
```

The outermost condition is `A && B`, where `A` is the pattern check. If the whole condition is true, `A` must be true, so `text` is usable in the sub-expression and the `if` body.

If `|| fallback` is moved outside:

```java
if (value instanceof String text && text.length() > 3 || fallback) {
    // Cannot rely on text here.
}
```

The condition can be true solely because `fallback` is true, even if `value` is not a `String`. Therefore, the compiler cannot guarantee the pattern matched in the `if` body.

When refactoring, make structure explicit with parentheses and check both boolean semantics and variable usage sites. Parentheses might not alter precedence as intended if misplaced.

## 6. Checking the negation operator `!` and guard clauses

The following guard clause pattern allows using the pattern variable after the `if` statement:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("value must be a String");
    }

    return text.strip();
}
```

If the pattern does not match, `throw` terminates flow. If execution reaches `return text.strip()`, the pattern definitely matched.

When changing `throw` to a helper call that only logs, flow can continue and the variable is no longer guaranteed:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        logInvalid(value); // This method can return normally.
    }

    return text.strip(); // Compile error: non-matching branch can continue.
}
```

Fix by keeping a flow-terminating statement in the invalid branch:

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        logInvalid(value);
        throw new IllegalArgumentException("value must be a String");
    }

    return text.strip();
}
```

After refactoring, verify that every path where the pattern has not matched actually ends with `return`, `throw`, or a control construct that cannot continue to the variable usage site.

## 7. Refactoring conditions into helper methods

A helper returning `boolean` returns only the check result; it does not pass a pattern variable out to the caller:

```java
static boolean isNonBlankText(Object value) {
    return value instanceof String text && !text.isBlank();
}

static void process(Object value) {
    if (isNonBlankText(value)) {
        // No pattern variable text in this scope.
    }
}
```

If the caller needs a `String` variable, keep the pattern in the caller and move the additional check into a helper taking `String`:

```java
static boolean isNonBlankText(String text) {
    return !text.isBlank();
}

static void process(Object value) {
    if (value instanceof String text && isNonBlankText(text)) {
        System.out.println(text.strip());
    }
}
```

If the goal is to encapsulate both type conversion and returning a typed result, design the helper to return an appropriate data type, such as `Optional<String>`:

```java
import java.util.Optional;

static Optional<String> asString(Object value) {
    if (value instanceof String text) {
        return Optional.of(text);
    }
    return Optional.empty();
}

static void process(Object value) {
    asString(value).ifPresent(text -> System.out.println(text.strip()));
}
```

Do not use a `boolean` helper expecting the compiler to link the return value to a pattern variable inside the helper. Method boundaries do not propagate flow scope to the caller.

## 8. Checking the ternary conditional expression `?:`

With the ternary operator, the branch after `?` is evaluated when the condition is true; the branch after `:` is evaluated when the condition is false. The pattern variable must reside in the branch where the condition's result proves the pattern matched:

```java
static String display(Object value) {
    return value instanceof String text
            ? text.strip()
            : "(not a string)";
}
```

If the condition is negated, the variable can be used in the branch after `:`:

```java
static String display(Object value) {
    return !(value instanceof String text)
            ? "(not a string)"
            : text.strip();
}
```

After refactoring, do not move `text` outside the ternary expression without another check confirming the type. For instance, saving the result in `String label` does not make the pattern variable `text` automatically exist in subsequent statements.

## 9. Compiler verification workflow

When refactoring conditions with pattern matching, you can use the following workflow:

1. **Keep edits minimal:** isolate the expression just changed; avoid modifying multiple unrelated conditions at once.
2. **Check operators:** determine which operand runs when the preceding condition is true or false; pay attention to short-circuiting of `&&` and `||`.
3. **Check each usage site:** the right-hand side, `if` body, `else` branch, `?` branch, `:` branch, and statements after a guard may have different scopes.
4. **Compile targeting Java 16:** use `javac --release 16` to verify target syntax and APIs.
5. **Read the first error:** errors about a variable not found or not in scope usually indicate the pattern is not proved at the usage site. Fix the condition before replacing with a manual cast.
6. **Run behavioral tests:** the compiler does not verify business logic, side effects, or every runtime branch. Test `null` values, matching types, non-matching types, empty strings, and relevant fallback conditions.

Example command to compile a class declaring `package example;`, run from the project root directory and using the current directory as the output destination:

```bash
javac --release 16 -Xlint:all -d . src/main/java/example/PatternBooleanCheck.java
```

For multi-class projects, pass all required source files or use the project's build configuration with Java 16 release level. `--release 16` checks language and APIs against Java 16; no preview flag is needed for `instanceof` pattern matching finalized in this release.

## 10. Complete example to verify after refactoring

```java
package example;

import java.util.Optional;

public class PatternBooleanCheck {

    static boolean isAllowed(String text) {
        return !text.isBlank() && text.length() <= 40;
    }

    static Optional<String> asString(Object value) {
        if (value instanceof String text) {
            return Optional.of(text);
        }
        return Optional.empty();
    }

    static String inlineCheck(Object value) {
        if (value instanceof String text && isAllowed(text)) {
            return text.strip();
        }
        return "(invalid)";
    }

    static String guardCheck(Object value) {
        if (!(value instanceof String text) || !isAllowed(text)) {
            return "(invalid)";
        }
        return text.strip();
    }

    static String helperCheck(Object value) {
        return asString(value)
                .filter(PatternBooleanCheck::isAllowed)
                .map(String::strip)
                .orElse("(invalid)");
    }

    public static void main(String[] args) {
        Object[] samples = {" Java 16 ", "   ", 42, null};

        for (Object sample : samples) {
            System.out.println(inlineCheck(sample));
            System.out.println(guardCheck(sample));
            System.out.println(helperCheck(sample));
        }
    }
}
```

This example shows three different ways to structure the logic:

- `inlineCheck` keeps the pattern and check condition in the same `&&` expression.
- `guardCheck` rejects wrong types or failing content early; after `if`, the pattern is confirmed.
- `helperCheck` uses `Optional<String>` to pass a typed value across the method boundary, without expecting a pattern variable inside the helper to appear in the caller.

This can be compiled with JDK 16 or later:

```bash
javac --release 16 -Xlint:all -d . src/main/java/example/PatternBooleanCheck.java
java -cp . example.PatternBooleanCheck
```

## 11. Distinguishing compile checks from runtime testing

| Check type | Can verify | Cannot verify automatically |
|---|---|---|
| Compiling with `javac --release 16` | Java 16 syntax, data types, pattern scope, and capture requirements | Correct business results for all inputs. |
| Unit tests | Behavior of branches executed with test data | Untested branches or flow scoping errors already blocked by the compiler. |
| Integration tests | Interactions between components and real data sources | Correctness of unexecuted boolean expressions. |
| Static analysis/IDE inspection | Some type, nullability, and code quality issues | Fully replacing the compiler and runtime testing. |

The compiler is a mandatory step to confirm pattern variables remain in valid scope after refactoring. Unit tests and integration tests provide evidence of actual runtime behavior. The two kinds of verification serve different purposes and should be used together.

## 12. Checklist when refactoring boolean expressions with patterns

- Is the `instanceof` check still placed before operands that use the variable in an `&&` chain?
- Did changing `&&` to `||` or moving parentheses allow the `if` body to run when the pattern has not matched?
- Was a condition extracted into a boolean variable with the expectation that the pattern variable would remain available in a later branch?
- Was logic moved into a `boolean`-returning helper expecting the binding to propagate to the caller?
- With a guard clause, do all non-matching paths end with `return` or `throw`?
- With `?:`, is the variable used only in the branch where the condition proves the pattern matched?
- Have you compiled with `--release 16` and run tests for valid, invalid, `null`, and fallback cases?

When refactoring boolean expressions with pattern matching, preserve the control-flow relationships the compiler uses to prove a pattern has matched. Extracting a boolean result or moving logic into a `boolean`-returning helper does not carry the pattern variable along. Compiling with `javac --release 16`, then runtime-testing important branches, catches scope errors early and verifies the behavior of modern Java code.
