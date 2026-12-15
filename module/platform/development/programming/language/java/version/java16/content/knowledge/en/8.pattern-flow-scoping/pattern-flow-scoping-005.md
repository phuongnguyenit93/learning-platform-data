# Negating patterns and writing guard clauses with return or throw

Pattern matching for `instanceof` was finalized in Java 16. The syntax `value instanceof String text` both checks the runtime type and creates a pattern variable `text` with static type `String`. The compiler allows using the variable in places where control flow proves the check has matched.

A very useful idiom is negating the pattern inside an `if` condition, then exiting the invalid branch early with `return` or `throw`:

```java
if (!(value instanceof String text)) {
    return;
}

System.out.println(text.strip());
```

When execution reaches the statement after `if`, the negated condition is guaranteed to be false. Therefore, the original pattern matched and `text` is allowed to be used. This organization is commonly called a **guard clause**: check input preconditions at the start of a method, handle non-conforming cases immediately, and keep the main processing straight and easy to read.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful alongside `record` and the Stream APIs. This lesson focuses on pattern negation, variable scope after a guard clause, and choosing between `return` and `throw`. The examples use standardized Java syntax and do not rely on experimental or deprecated features.

## 1. Understanding the negated pattern condition

Consider the expression:

```java
!(value instanceof String text)
```

The `instanceof` check returns `true` when `value` is a non-`null` `String`, while binding the pattern `text`. The `!` operator inverts the result:

- Negated condition is true: `value` is not a `String` or is `null`; the pattern did not match.
- Negated condition is false: `value` is a `String`; the pattern matched and `text` can be used in places permitted by flow scoping.

Example using both branches:

```java
static void describe(Object value) {
    if (!(value instanceof String text)) {
        System.out.println("Value is not a string");
    } else {
        // The else branch runs when the original pattern matched.
        System.out.println("String: " + text);
    }
}
```

The variable `text` is present in the `else` branch because that branch runs only when the negated condition is false. The `if` branch cannot use `text` because that branch itself represents the pattern not matching.

## 2. Using `return` to exit early for non-matching cases

If a non-string value means the method has nothing further to do, you can use `return`:

```java
static void printNormalized(Object value) {
    if (!(value instanceof String text)) {
        return;
    }

    // Here, text is definitely a String.
    System.out.println(text.strip());
}
```

The compiler analyzes two paths:

1. If the pattern does not match, the negated condition is true and `return` exits the method.
2. If execution continues past the `if` statement, the negated condition must be false; hence `value instanceof String text` was true.

Because every path where the pattern did not match has terminated, `text` is in scope for the remainder of the method.

You can return a fallback value if that is the explicit contract of the method:

```java
static String displayText(Object value) {
    if (!(value instanceof String text)) {
        return "(no string content)";
    }

    return text.strip();
}
```

`return` may return a value or nothing, depending on the method's return type. What matters for flow scoping is that the non-matching branch cannot continue to the statement using `text`.

## 3. Using `throw` when input violates the contract

If a method strictly requires a `String` value, a non-matching case can be treated as an input error. Use `throw` to throw an exception:

```java
static String normalizeName(Object value) {
    if (!(value instanceof String name)) {
        throw new IllegalArgumentException("name must be a String");
    }

    String normalized = name.strip();
    if (normalized.isEmpty()) {
        throw new IllegalArgumentException("name must not be empty");
    }

    return normalized;
}
```

When the pattern does not match, `throw` terminates execution in that branch by throwing an exception. If execution reaches `name.strip()`, the type check succeeded. After the first guard, `name` remains in scope in subsequent statements, including the empty-string guard.

`IllegalArgumentException` is appropriate when an argument does not meet the requirements of the method. The specific exception type should reflect the API contract and how the application handles errors.

## 4. Why must the branch end with `return` or `throw`?

The compiler only allows using a pattern variable after `if` if every path capable of reaching that location proves the pattern has matched. Merely logging or calling an error-reporting method does not provide this guarantee:

```java
static void reject(Object value) {
    System.err.println("Invalid value: " + value);
}

static void process(Object value) {
    if (!(value instanceof String text)) {
        reject(value);
        // reject can complete normally, so flow can still continue.
    }

    // Compile error: compiler cannot prove text matched.
    System.out.println(text.toUpperCase());
}
```

Even if the author knows the intent of `reject`, the compiler does not infer that an arbitrary method always throws an exception or terminates the program. A `void` signature permits the method to return normally. Write the flow-terminating statement directly in the branch to be rejected:

```java
static void process(Object value) {
    if (!(value instanceof String text)) {
        reject(value);
        return;
    }

    System.out.println(text.toUpperCase());
}
```

In this example, `reject` only records the error; `return` is the statement that ensures the method does not continue when the pattern has not matched.

## 5. Pattern negation with multiple conditions

A guard clause can check additional business conditions. When using `||`, if the left-hand side is a negated pattern, the right-hand side is evaluated only when the original pattern matched:

```java
static void printCommand(Object value) {
    if (!(value instanceof String command)
            || command.isBlank()
            || !command.startsWith("run:")) {
        return;
    }

    // command is a non-blank string with prefix run:.
    System.out.println(command.strip());
}
```

Evaluation order:

1. If `value` is not a `String` or is `null`, the negated expression is true. Java skips the remaining operands and executes `return`.
2. If `value` is a `String`, the negated operand is false. Java then evaluates `command.isBlank()`.
3. If the string is blank, the second operand is true; the remaining operands are skipped and the method returns.
4. If the string is not blank, Java checks the prefix `run:`. If the prefix is wrong, the method also returns.
5. Only when the entire OR expression is false does execution continue after `if`. At that point `command` is guaranteed to be a valid string satisfying the checked conditions.

In this expression, `command` is usable in the right-hand operands after the pattern and after the `if` statement. It is not guaranteed inside the `if` body, because that body also runs when the pattern has not matched.

## 6. Handling `null` with a guard clause

`instanceof` returns `false` when its operand is `null`. Therefore, a pattern-checking guard clause also rejects `null`:

```java
static int lengthOfText(Object value) {
    if (!(value instanceof String text)) {
        return 0;
    }

    return text.length();
}
```

If `value` is `null`, the method returns `0` before calling any method on `text`. If the application needs to distinguish `null` from a wrong-type object, you can check `null` separately and give an appropriate message:

```java
static String requireText(Object value) {
    if (value == null) {
        throw new IllegalArgumentException("text must not be null");
    }

    if (!(value instanceof String text)) {
        throw new IllegalArgumentException("text must be a String");
    }

    return text.strip();
}
```

After the `null` guard, the pattern is still needed to prove the object's type. Because the second guard throws an exception if the pattern does not match, `text` can be used in the `return` statement.

## 7. Guard clause versus handling in `else`

The two styles below can express the same business rule:

**Using `else`:**

```java
static void printText(Object value) {
    if (!(value instanceof String text)) {
        System.out.println("Ignoring non-string value");
    } else {
        System.out.println(text.strip());
    }
}
```

**Using a guard clause:**

```java
static void printText(Object value) {
    if (!(value instanceof String text)) {
        System.out.println("Ignoring non-string value");
        return;
    }

    System.out.println(text.strip());
}
```

Guard clauses are useful when the main processing is long or has multiple steps: invalid cases are resolved right at the start of the method, reducing nesting and making the success path easy to follow. If the false branch has only one short action and the rest is concise, `else` is also a readable choice.

## 8. Choosing `return` or `throw`?

| Situation | Appropriate termination | Example |
|---|---|---|
| Wrong-type value is an ignorable case | `return;` | Ignore a non-string event in an optional handler. |
| Method has a specified default return value | `return value;` | Return a fallback message or default result per contract. |
| Wrong-type argument violates the method call contract | `throw` | Throw `IllegalArgumentException` when the API requires a `String`. |
| State cannot proceed per business rules | `throw` appropriate type | Report a validation failure or illegal state. |

Do not use an arbitrary sentinel return value if it prevents callers from distinguishing valid data from rejected data. Conversely, do not throw an exception for a normal case that the method contract allows ignoring.

## 9. Common mistakes

**Forgetting the negation sign:**

```java
if (value instanceof String text) {
    return;
}

// Cannot use text here: the continuing path is the false-pattern case.
```

To use the variable after `if` via a guard clause, the early-exit branch must be the non-matching branch:

```java
if (!(value instanceof String text)) {
    return;
}
System.out.println(text);
```

**Only calling an error-reporting method without terminating flow:** the compiler cannot know that the method always throws an exception. Add `return` or `throw` directly in the branch.

**Using the variable inside the guard body:** with `if (!(value instanceof String text))`, the `if` body is the non-matching branch, so `text` cannot be used there. The variable is usable in the `else` branch or after the `if` statement when the non-matching branch terminates.

**Assuming `instanceof` needs a separate `null` check:** the pattern does not match `null`, so a pattern guard already handles this case. Only separate the `null` check when business requirements demand a different message or behavior.

## 10. Complete example

```java
public class PatternGuardDemo {

    static String normalizeOrDefault(Object value) {
        if (!(value instanceof String text)) {
            return "(empty)";
        }

        if (text.isBlank()) {
            return "(empty)";
        }

        return text.strip();
    }

    static String requireIdentifier(Object value) {
        if (!(value instanceof String identifier)) {
            throw new IllegalArgumentException("identifier must be a String");
        }

        String normalized = identifier.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("identifier must not be empty");
        }

        return normalized;
    }

    public static void main(String[] args) {
        System.out.println(normalizeOrDefault("  Java 16  "));
        System.out.println(normalizeOrDefault("   "));
        System.out.println(normalizeOrDefault(42));
        System.out.println(normalizeOrDefault(null));

        System.out.println(requireIdentifier("  customer-01  "));
    }
}
```

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check code at the Java 16 language level:

```bash
javac --release 16 PatternGuardDemo.java
java PatternGuardDemo
```

## 11. How to apply this in modern Java code

- Place a negated `!(value instanceof Type variable)` check at the start of a method when you need to reject wrong-type values early.
- End the non-matching branch with `return` if it can be ignored or has a default result; use `throw` if the input violates the contract.
- After the guard clause, use the compiler-verified pattern variable directly without casting again.
- With multiple conditions, put the pattern at the start of the check chain and leverage short-circuiting so secondary conditions evaluate only after the variable is initialized.
- Keep error messages, exception types, and default values consistent with the method's contract.

Negating a pattern combined with `return` or `throw` makes invalid cases explicit and produces a main processing flow with less nesting. Flow scoping ensures the pattern variable is used only after all non-matching paths have terminated. This is a stable idiom that continues to apply in modern Java.
