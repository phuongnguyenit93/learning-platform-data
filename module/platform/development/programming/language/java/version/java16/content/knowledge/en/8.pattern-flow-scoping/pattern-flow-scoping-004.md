# Why || does not allow using a variable not guaranteed to be initialized

Pattern matching for `instanceof` was finalized in Java 16. When a type check matches, Java creates a **pattern variable** with the checked type. The compiler only allows using this variable in places where control flow proves the pattern has matched.

The `||` operator (short-circuit OR) often causes confusion when combined with pattern variables. The right-hand side of `||` runs only when the left-hand side is false. With a normal `instanceof` pattern, the left-hand side being false is precisely the case where the pattern has not matched. Therefore, a pattern variable cannot be used arbitrarily on the right-hand side or inside the `if` body.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful in modern Java, alongside `record` and the Stream APIs. This lesson explains the relationship between `||`, short-circuiting, and the match state of a pattern, and also shows the case where negating a pattern allows using the variable on the right-hand side. The examples use standardized syntax and require no preview features.

## 1. `||` evaluates the right-hand side when the left-hand side is false

The `||` operator performs short-circuit OR evaluation:

1. Java evaluates the left-hand side.
2. If the left-hand side is true, the entire expression is already true, so Java skips the right-hand side.
3. If the left-hand side is false, Java must evaluate the right-hand side to determine the result.

Standard example:

```java
if (isCached() || loadFromDatabase()) {
    System.out.println("Data found");
}
```

If `isCached()` returns `true`, `loadFromDatabase()` is not called. If the left-hand side returns `false`, Java calls the method on the right-hand side.

This characteristic matters for pattern matching: a location evaluated after a false `instanceof` operand cannot assume that the pattern matched.

## 2. Why cannot a positive pattern be used on the right-hand side?

Consider the following expression:

```java
if (value instanceof String text || text.isEmpty()) {
    System.out.println("Processed");
}
```

This snippet does not compile because `text` is not in scope on the right-hand side. For Java to evaluate `text.isEmpty()`, the left-hand side `value instanceof String text` must be false. At that point, the pattern has not matched and `text` has not been assigned.

Reading both cases:

- If `value` is a `String`, the left-hand side is true. Java skips the right-hand side; `text` matched, yet the right-hand side does not run.
- If `value` is not a `String` or is `null`, the left-hand side is false. Java evaluates the right-hand side, but there is no valid `text` variable on which to call `isEmpty()`.

This is a conflict between the evaluation condition of `||` and the condition required for a pattern variable to hold a value. With `&&`, the right-hand side runs only when the left-hand side is true; with `||`, the right-hand side runs only when the left-hand side is false.

## 3. Why cannot the `if` body use the variable either?

A pattern variable can be used in the `if` body when a true condition proves the pattern has matched. However, with an OR expression, a true condition does not imply that the `instanceof` operand was true.

```java
static boolean fallbackAllowed(Object value) {
    return value == null;
}

static void handle(Object value) {
    if (value instanceof String text || fallbackAllowed(value)) {
        // Cannot use text here.
        System.out.println("Condition was true");
    }
}
```

The `if` body can be executed along two paths:

- The pattern matched and the left-hand side was true.
- The pattern did not match, but `fallbackAllowed(value)` returned `true`.

The compiler must consider all paths that can reach the `if` body. Because there is a path where the pattern has not matched, `text` is not guaranteed to hold a value there.

The `else` branch cannot use `text` in this pattern either. If the entire OR expression is false, both the left-hand side and the right-hand side must be false; that alone confirms the pattern on the left-hand side did not match.

## 4. Rule to remember: an OR being true does not prove each operand is true

For an expression `A || B`, a true result only indicates that at least one of the two operands is true. It does not tell you that `A` is definitely true. Therefore, if a pattern variable is assigned only when `A` is true, the `if` body cannot default to using that variable.

| Location | What Java knows for `A || B` |
|---|---|
| Right-hand side `B` | `A` is false, so you cannot rely on a positive pattern declared in `A`. |
| `if` body | Either `A` is true or `B` is true; `A` is not guaranteed to be true. |
| `else` branch | Both `A` and `B` are false; a positive pattern in `A` definitely did not match. |

This is why you should not loosely assume that “if the `if` condition is true, every pattern variable in the condition is usable”. The compiler needs proof that the specific pattern matched on every path reaching the point of use.

## 5. Special case: negating the pattern on the left-hand side

`||` does not forbid every use of a pattern variable. If the left-hand side is the negation of a pattern, when the left-hand side is false, the inner pattern must be true.

```java
static void printNonBlank(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return;
    }

    // text has matched and the string is not blank according to isBlank().
    System.out.println(text.strip());
}
```

In this expression, `text` is usable on the right-hand side `text.isBlank()`. Java evaluates the right-hand side only when the left-hand side is false. Since the left-hand side is `!(value instanceof String text)`, when it is false, the inner `instanceof` was true and `text` has been assigned.

We can analyze the outcomes:

- If `value` is not a `String` or is `null`, the negated expression on the left is true. Java skips the right-hand side and enters the `if` body, where `return` exits the method.
- If `value` is an empty or whitespace-only string, the left-hand side is false, Java checks `text.isBlank()`, which is true, and the `if` body exits the method.
- If `value` is a string with content, both the left-hand and right-hand sides are false. The whole condition is false, so execution continues after `if`.

When execution continues, the compiler proves `text` definitely matched. This is the **guard clause** pattern: eliminate invalid cases early, then process the verified data in the rest of the method.

## 6. Why is the variable still unusable in the `if` body of the negated example?

In the previous example, even though `text` is usable on the right-hand side, you cannot arbitrarily use it inside the `if` body:

```java
if (!(value instanceof String text) || text.isBlank()) {
    // Cannot use text here.
    return;
}
```

The `if` body runs when the entire expression is true. That can happen immediately because the left-hand side is true, meaning the pattern has not matched. It can also happen because the left-hand side is false and `text.isBlank()` is true. The compiler cannot guarantee the pattern matched on all paths entering the `if` body.

Conversely, the `else` branch of this exact condition runs only when the entire expression is false. When OR is false, the left-hand side must be false; because the left-hand side is a negation, the inner pattern is definitely true. Thus, `text` can be used in the `else` branch:

```java
if (!(value instanceof String text) || text.isBlank()) {
    System.out.println("No valid string");
} else {
    // OR being false proves text is a non-blank String.
    System.out.println(text.strip());
}
```

## 7. Use `&&` when all conditions must be true together

If the goal is to confirm a value has the desired type and then check additional properties of it, `&&` usually expresses the intent directly:

```java
static void printLongText(Object value) {
    if (value instanceof String text && !text.isBlank() && text.length() > 20) {
        System.out.println(text);
    }
}
```

Each subsequent operand is evaluated only when all previous operands are true. Therefore:

- `text` has been created before calling `isBlank()`.
- `length()` is called only when the value is a non-blank `String`.
- The `if` body runs only when all three conditions are true.

If `&&` is replaced with `||`, the meaning changes to “only one condition needs to be true”. Besides potentially causing the program to accept unwanted data, that style also fails to guarantee the pattern variable matched in the `if` body.

## 8. When you need to accept multiple data types

Sometimes OR is used to accept one of multiple types. In that situation, you should not expect a single concrete pattern variable to represent every case:

```java
static void handleValue(Object value) {
    if (value instanceof String text) {
        System.out.println("String: " + text.toUpperCase());
    } else if (value instanceof Integer number) {
        System.out.println("Integer: " + number.intValue());
    } else {
        System.out.println("Unsupported type");
    }
}
```

Each branch confirms a separate type and uses its corresponding pattern variable. This approach is clearer than an OR condition combining different types and then trying to call methods specific to one of them.

If the accepted types share a suitable supertype or interface, you can check that common type:

```java
static void printSequence(Object value) {
    if (value instanceof CharSequence sequence && sequence.length() > 0) {
        System.out.println(sequence);
    }
}
```

Both `String` and `StringBuilder` implement `CharSequence`, so checking the common type allows processing both through the same `sequence` variable.

## 9. Quick comparison table of `&&` and `||`

| Expression | Right-hand side evaluated when | Pattern variable usable on right-hand side? |
|---|---|---|
| `value instanceof String text && text.isEmpty()` | Pattern matches | Yes |
| `value instanceof String text || fallback()` | Pattern does not match | No |
| `!(value instanceof String text) || text.isBlank()` | Pattern matches | Yes |
| `!(value instanceof String text) && text.isBlank()` | Pattern has not matched | No |

Notice that the third case is not an arbitrary exception. It follows the same flow scoping rule: the right-hand side of `||` runs only when the left-hand side is false; the negation being false means the original pattern is true.

## 10. How to fix compiler scope errors

When the compiler reports that a pattern variable cannot be found or has not matched, check in order:

1. In which operand of the expression is the pattern variable declared?
2. Does `&&` or `||` determine the condition under which the next operand is evaluated?
3. At the variable usage site, do the outcomes of preceding operands prove the pattern matched, or could it have been false?
4. If multiple types must be handled, can you split into `if` / `else if` so each branch has its own pattern, or use a common interface?

Do not fix errors by forcing a cast without first confirming the runtime type. Restructure the condition so the compiler can prove the pattern matched before accessing the variable.

`||` is appropriate when only one of the conditions needs to be true. It does not guarantee that a pattern on the left-hand side matched when the right-hand side or `if` body executes. `&&` is appropriate when you need to confirm a type first and then inspect the data further. With `||` combined with pattern negation, read the true/false direction carefully: the right-hand side can use the variable when the negation is false, whereas the `if` body may still have a path where the pattern did not match. These rules continue to apply in modern Java.
