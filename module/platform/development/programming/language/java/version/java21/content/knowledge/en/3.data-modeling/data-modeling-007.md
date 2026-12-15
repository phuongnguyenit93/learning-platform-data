# Type patterns with instanceof and control-flow variable scoping

Type patterns with the `instanceof` operator let you test an object's type and declare a variable representing the value confirmed to belong to that type in a single expression. Java 21 supports this feature as a standard part of the language; preview does not need to be enabled. Combined with flow scoping (variable scoping by control flow), the compiler determines precisely which segments of code can safely use the pattern variable.

This technique is especially useful when processing data of a general type such as `Object`, inputs from APIs, heterogeneous data structures, or return values that can take multiple types. Instead of checking the type and casting manually, code can perform both steps in one expression and let the compiler verify variable scope.

## 1. Syntax and how it works

Basic type pattern syntax:

```java
expression instanceof ReferenceType variableName
```

Example:

```java
static String display(Object value) {
    if (value instanceof String text) {
        return text.strip();
    }
    return String.valueOf(value);
}
```

In the expression `value instanceof String text`, Java performs the following steps:

1. Evaluates the value of `value`.
2. Checks whether the value is non-`null` and can be treated as a `String` at runtime.
3. If the check succeeds, binds the pattern variable `text` with declared type `String`.
4. If the check fails, the expression evaluates to `false` and the variable `text` is not considered matched.

The variable `text` has static type `String`, so `String` methods can be called directly without casting. A type pattern does not create a new `String` object; it binds a name to the type-checked value.

This style combines type testing and variable binding in one expression. The compiler also enforces that the variable is used only where the pattern is guaranteed to have matched.

### 1.1. How does a type pattern differ from a regular type check?

The expression `value instanceof String` only returns a boolean result. When using a type pattern, `value instanceof String text` performs the same check while also providing the variable `text` typed as `String` in the branch where the check succeeds.

Example:

```java
static int lengthOf(Object value) {
    if (value instanceof CharSequence sequence) {
        return sequence.length();
    }
    return 0;
}
```

Here the pattern type is `CharSequence`, not `String`. Therefore, the variable `sequence` only allows calling operations declared on `CharSequence`, even though the actual runtime object may be a `String` or another implementing class.

The type declared in the pattern determines which operations the code is allowed to invoke. Choose a type specific enough for the task while avoiding assumptions that the runtime type is always a single concrete implementation class.

### 1.2. Null values and pattern matching

With `instanceof`, a `null` value always causes the check to evaluate to `false`. Consequently, the pattern does not match and the pattern variable is not bound:

```java
Object value = null;

if (value instanceof String text) {
    // This branch does not execute when value is null.
    System.out.println(text.length());
}
```

There is no need for a separate `value != null` check when the sole purpose is determining whether the value belongs to a reference type. The `instanceof` test already handles the `null` case.

### 1.3. Applicability of the pattern type

The type in the pattern must be compatible with the static type of the expression. For example, when a variable already has type `String`, testing `String` again is redundant and rejected by the compiler because the pattern would always succeed:

```java
String name = "Lan";

// Invalid: the type of name is already String.
// if (name instanceof String text) { ... }
```

Conversely, when a value has a general type like `Object`, checking `instanceof String text` is meaningful because the runtime value may be a `String` or another type.

With generics, type argument information is typically erased at runtime (type erasure). When testing a value of a general type such as `Object`, use a type checkable at runtime, such as `List<?>`, and then check individual elements if you need to determine element types:

```java
if (value instanceof java.util.List<?> items) {
    for (Object item : items) {
        if (item instanceof String text) {
            System.out.println(text.strip());
        }
    }
}
```

You cannot rely on a type pattern to arbitrarily check erased generic type arguments, such as testing whether an `Object` value is a `List<String>`. The runtime does not retain sufficient information for such a type check.

## 2. What is flow scoping?

Flow scoping is the mechanism that determines the usage scope of a pattern variable based on execution flow and pattern match outcomes. A variable's scope does not depend solely on curly braces; the compiler analyzes conditions to know at each location whether the pattern is guaranteed to have matched.

With a simple structure:

```java
if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

The variable `text` is usable in the `if` body because that body executes only when the check succeeds.

In the `else` branch, the pattern is not guaranteed to have matched, so `text` cannot be used:

```java
if (value instanceof String text) {
    System.out.println(text.length());
} else {
    // text is not in scope here.
    System.out.println("Value is not a String");
}
```

After the entire `if` statement, `text` is likewise unavailable in the general case, because control flow could have taken the false branch without matching the pattern.

This differs from a local variable declared in an enclosing scope and assigned later. A pattern variable is available only where the compiler can prove it has been bound.

## 3. Flow scoping with the && operator

The `&&` operator evaluates its right-hand side only when the left-hand side evaluates to `true`. Therefore, if a pattern on the left-hand side matches when the condition is true, the pattern variable can be used on the right-hand side.

```java
static boolean isNonBlankText(Object value) {
    return value instanceof String text && !text.isBlank();
}
```

In the expression above:

- If `value` is not a `String` or is `null`, the left-hand side is `false`; the right-hand side is not evaluated.
- If the left-hand side is `true`, the variable `text` has been bound and `isBlank()` can be called.
- The entire expression returns `true` only when the value is a `String` and its content is not blank.

The pattern variable can also be used inside the branch body:

```java
if (value instanceof String text && text.length() >= 3) {
    System.out.println("Valid code: " + text);
}
```

If the first condition does not match, Java does not evaluate the second condition. If the first condition matches, `text` is guaranteed to be a `String` when the second condition is evaluated.

You cannot use a pattern variable on the right-hand side of `&&` if the path reaching the right-hand side does not guarantee the pattern matched. The following example is invalid:

```java
// Invalid: the right-hand side is evaluated when the pattern did not match.
// if (!(value instanceof String text) && text.isBlank()) { ... }
```

When the left-hand side of that expression is `true`, it means the `instanceof` check failed. Thus, there is no valid binding for `text` on the right-hand side.

## 4. Flow scoping with the || operator and negation !

The `||` operator evaluates its right-hand side only when the left-hand side is `false`. Therefore, a pattern variable can be in scope on the right-hand side if a `false` outcome on the left-hand side proves the pattern matched.

Example:

```java
static String requireText(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException("A non-empty string is required");
    }
    return text.strip();
}
```

This is a useful way to write a guard clause:

1. If `value` is not a `String`, the negated expression returns `true`; the right-hand side of `||` does not run and the method throws an exception.
2. If `value` is a `String`, the negated expression returns `false`; the pattern has matched, so the right-hand side is allowed to use `text`.
3. If the string is blank, the method throws an exception.
4. If the `if` statement completes normally, the condition must have been `false`; hence `text` is definitely bound and can be used after the statement.

Conversely, a pattern on the left-hand side of `||` does not make the variable available on the right-hand side in the normal case:

```java
// Invalid: the right-hand side runs when the check on the left-hand side is false.
// if (value instanceof String text || text.isBlank()) { ... }
```

When the right-hand side is evaluated, `value instanceof String text` has returned `false`; the variable `text` has not been bound.

Negation `!` inverts the boolean result and also inverts which branch guarantees the pattern matched. You can use this to fail early and then continue processing:

```java
static int countCharacters(Object value) {
    if (!(value instanceof String text)) {
        return 0;
    }

    // If execution reaches here, the pattern has matched.
    return text.length();
}
```

The `return` statement in the non-matching branch prevents flow from continuing past that branch. Every execution path reaching `return text.length()` has passed the check successfully, so `text` is valid at that point.

If the body of the check branch can still complete normally, the compiler cannot conclude that the pattern matched in the subsequent statement:

```java
if (!(value instanceof String text)) {
    System.out.println("Not a String");
}

// Invalid: the branch above can complete normally when the pattern has not matched.
// System.out.println(text.length());
```

## 5. Flow scoping in conditional expressions and loops

### 5.1. Ternary conditional operator

In a ternary conditional expression, the second branch is evaluated only when the condition is `true`. Therefore, the pattern variable can be used in that branch:

```java
String label = value instanceof String text
        ? text.strip()
        : "Value is not a string";
```

The variable `text` cannot be used in the branch after `:`, because that branch is chosen when the pattern does not match.

### 5.2. while and for statements

A loop's condition is evaluated before each execution of the loop body. If a pattern appears in the condition, the pattern variable can be used inside the loop body because the body runs only when the condition is `true`.

```java
Object current = "first record";

while (current instanceof String text && !text.isBlank()) {
    System.out.println(text.strip());
    current = null;
}
```

On each condition evaluation, Java re-evaluates the expression and binds the pattern variable if the current value matches the type. The variable `text` is usable only in the remainder of the condition after the pattern matches and inside the corresponding loop body.

The same reasoning applies to the condition of a `for` loop. When a loop terminates because its condition is false, you cannot assume the pattern variable matched; therefore, do not use that variable after the loop unless control flow proves the necessary condition.

## 6. Rules for pattern variables

A variable declared in a type pattern has several characteristics to remember:

- **Clear static type:** the type declared in the pattern determines which members can be accessed.
- **Available only when matched:** flow scoping restricts the variable to regions where the pattern definitely succeeded.
- **Cannot be reassigned:** a pattern variable is an implicitly `final` local variable; a new value cannot be assigned to it.
- **Does not copy the object:** the variable references the exact value that was tested.
- **Does not guarantee generic types at runtime:** type erasure limits which type arguments can be tested with `instanceof`.

Example of non-reassignability:

```java
if (value instanceof String text) {
    System.out.println(text);
    // text = "new value"; // Invalid: pattern variable is final.
}
```

Because a pattern variable cannot be reassigned, it is also suitable for use inside lambdas within its valid scope, provided Java's capture rules are met.

A pattern variable name should reflect the meaning of the type after checking, such as `text`, `sequence`, `number`, or `items`. Avoid reusing a name already occupied by another local variable in an overlapping scope, as that can cause duplicate declaration errors or make code harder to read.

## 7. Common errors and how to resolve them

| Error or usage | Cause | Resolution |
|---|---|---|
| Using a pattern variable in the `else` branch of a direct check | That branch runs when the pattern does not match | Move operations needing the variable into the matching branch |
| Using the variable on the right-hand side of `&&` after an unsuitable negated condition | The right-hand side can run when the pattern has not matched | Rearrange conditions so the right-hand side runs only after the pattern matches |
| Using the variable on the right-hand side of `||` even though the left-hand side can be `true` when the pattern matches | The right-hand side runs only when the left-hand side is `false`; binding state may not be guaranteed | Analyze the false condition of the left-hand side or restructure the condition |
| Using the variable after an `if` statement whose non-matching branch can continue | There is an execution path reaching that point without matching the pattern | Terminate the non-matching branch with `return`, `throw`, or appropriate control flow |
| Testing a type already guaranteed by the static type | The pattern is always true and unnecessary | Use the already-typed variable directly or test an appropriate more specific type |
| Attempting to check an erased generic type argument | The runtime lacks enough type information to perform that check | Use a checkable wildcard like `List<?>`, then check elements individually |

When encountering a pattern variable scope error, trace the possible execution paths rather than looking only at curly brace positions. The question to answer is: on every path reaching the point where the variable is used, is the pattern test guaranteed to have succeeded?

## 8. Applying type patterns in design and data processing

Type patterns are appropriate when a method accepts general data but needs to process each value according to its actual runtime type. For example, a formatting function might accept multiple data types:

```java
static String formatValue(Object value) {
    if (value == null) {
        return "(empty)";
    }

    if (value instanceof String text) {
        return text.strip();
    }

    if (value instanceof Number number) {
        return number.toString();
    }

    if (value instanceof java.time.LocalDate date) {
        return date.toString();
    }

    return value.toString();
}
```

Each branch identifies a data type and uses a pattern variable with the corresponding type. As a result, the handling for each data type is type-checked at compile time and needs no separate cast.

Even so, avoid overusing `Object` and checking types in many places if the business domain model can be expressed with interfaces, sealed hierarchies, or concrete data types. Type patterns are useful at boundaries handling heterogeneous data; in the core of a design, explicit static types usually express contracts and state constraints better.

## 9. Scope of use in Java 21

Pattern matching for `instanceof` has been a standard Java feature since Java 16 and continues to be supported in Java 21. When writing Java 21 applications, you can use type patterns and flow scoping directly without enabling `--enable-preview`.

To apply it properly, remember three points:

1. A type pattern both checks the runtime type and binds a variable with a concrete static type.
2. Flow scoping allows using the variable wherever control flow proves the pattern matched, including `&&` expressions, `||` expressions, negation, conditional branches, and loops.
3. A pattern variable is not available along every path; the compiler rejects code that might use the variable before the pattern is guaranteed to have succeeded.

Understanding these rules helps write Java 21 code that is more concise, type-safe, and readable when processing data with multiple runtime types.
