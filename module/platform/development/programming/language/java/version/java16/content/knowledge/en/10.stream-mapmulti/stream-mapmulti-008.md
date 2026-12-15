# Combining instanceof Patterns and mapMulti for Type Filtering with a Result Variable

Since Java 16, pattern matching for the `instanceof` operator allows checking a type and declaring a variable representing the matched value in the same expression. When combined with `Stream.mapMulti`, you can check the type of each element, use the pattern variable directly, and emit appropriate values into the resulting Stream.

This combination is useful when the source Stream contains multiple object types and the mapper needs to select certain types to process. Unmatched elements can emit no results; matched elements can emit one or more transformed values.

## 1. Why Combine instanceof Patterns with mapMulti?

Suppose a Stream has element type `Object`, containing strings, integers, floating-point numbers, and other types. We want to extract only the strings and convert them to uppercase.

With traditional type checking, the code typically had to check `instanceof`, cast, and only then use the value:

```java
if (value instanceof String) {
    String text = (String) value;
    emit.accept(text.toUpperCase());
}
```

Pattern matching for `instanceof` combines the type check and variable declaration:

```java
if (value instanceof String text) {
    emit.accept(text.toUpperCase());
}
```

Here:

- `value instanceof String` checks whether the object is a `String`.
- `text` is a pattern variable of type `String`.
- When the condition is true, `text` refers to the matched object itself.
- When the condition is false, the `if` body does not execute and `text` is not used.

Combined with `mapMulti`, an unmatched branch simply does not call the Consumer. A matched branch uses the pattern variable to produce and emit results without manual casting.

## 2. Basic Syntax with mapMulti

The following example filters elements of type `String` from a mixed list:

```java
import java.util.List;

List<Object> values = List.of(
    "Java",
    16,
    2.5,
    "Stream",
    true
);

List<String> texts = values.stream()
    .<String>mapMulti((value, emit) -> {
        if (value instanceof String text) {
            emit.accept(text);
        }
    })
    .toList();
```

Result:

```text
[Java, Stream]
```

The mapper receives each element of type `Object`. If the element is a `String`, the pattern variable `text` is created and sent via `emit.accept`. Elements of type `Integer`, `Double`, or `Boolean` do not call the Consumer and thus do not appear in the resulting Stream.

The type witness `.<String>mapMulti` explicitly specifies the output element type as `String`. Consequently, the Consumer in the mapper has type `Consumer<String>`.

## 3. Using the Pattern Variable to Process the Matched Value Immediately

A pattern variable does more than just eliminate casting. It also allows calling methods and reading properties of the matched value right inside the conditional branch.

For example, we want to normalize strings by trimming whitespace at both ends and converting to uppercase:

```java
import java.util.List;

List<Object> values = List.of(
    "  java  ",
    16,
    "  stream api ",
    false
);

List<String> normalized = values.stream()
    .<String>mapMulti((value, emit) -> {
        if (value instanceof String text) {
            String result = text.trim().toUpperCase();
            emit.accept(result);
        }
    })
    .toList();
```

Result:

```text
[JAVA, STREAM API]
```

The variable `text` has type `String`, so `trim()` and `toUpperCase()` can be called directly. The variable `result` holds the transformed value and is emitted downstream.

If the element is not a string, the mapper emits no result. This allows both type filtering and data transformation in the same `mapMulti` step.

## 4. Combining Multiple Pattern Types in One Mapper

A mixed Stream may contain multiple types that the application needs to handle with different rules. You can use an `if` and `else if` chain with corresponding pattern variables.

For example, strings are normalized, integers are turned into quantity labels, and floating-point numbers are formatted as ratio labels:

```java
import java.util.List;

List<Object> values = List.of(
    "Java",
    16,
    2.5,
    "Stream",
    true
);

List<String> descriptions = values.stream()
    .<String>mapMulti((value, emit) -> {
        if (value instanceof String text) {
            emit.accept("text: " + text.toUpperCase());
        } else if (value instanceof Integer number) {
            emit.accept("integer: " + number);
        } else if (value instanceof Double decimal) {
            emit.accept("decimal: " + decimal);
        }
    })
    .toList();
```

Result:

```text
[
  text: JAVA,
  integer: 16,
  decimal: 2.5,
  text: STREAM
]
```

The element `true` does not match any of the declared patterns and therefore produces no output. Each branch has a pattern variable with a concrete type, letting the compiler check method calls and conversions.

The order of branches should reflect the types you want to distinguish. If you check a supertype before a subtype, the supertype branch will match subtype objects as well and prevent later branches from ever running. For example, if you want to distinguish `Integer` from other `Number` types, check `Integer` before `Number`.

## 5. Using Additional Conditions Alongside a Pattern Variable

A pattern variable can be used in the remainder of a conditional expression when flow scoping rules guarantee that the variable has been initialized.

For example, emitting only strings that are non-empty and not blank:

```java
import java.util.List;

List<Object> values = List.of(
    "Java",
    "",
    "   ",
    16,
    "Stream"
);

List<String> nonBlankTexts = values.stream()
    .<String>mapMulti((value, emit) -> {
        if (value instanceof String text && !text.isBlank()) {
            emit.accept(text.trim());
        }
    })
    .toList();
```

Result:

```text
[Java, Stream]
```

The `&&` operator evaluates the right-hand side only when the left-hand side is true. If `value` is not a `String`, the variable `text` is not created and `!text.isBlank()` is not evaluated. When the right-hand side is evaluated, `text` is already available and can be used safely.

This style combines three actions in a single branch:

1. Check the object's type.
2. Check a condition on the matched value.
3. Emit the result if all conditions are true.

There is no need to declare an intermediate `Object` variable, cast, or nest another `if` when the condition can be clearly expressed with `&&`.

## 6. Using Negation and return to Reduce Nesting

Java 16 supports flow scoping for pattern variables in negated conditions. When the non-matching branch definitely terminates with `return`, the pattern variable can be used in the remainder of the method.

Example extracting label-emission logic into a helper method:

```java
import java.util.List;
import java.util.function.Consumer;

class TextEmitter {
    static void emitText(Object value, Consumer<String> emit) {
        if (!(value instanceof String text)) {
            return;
        }

        if (!text.isBlank()) {
            emit.accept(text.trim());
        }
    }

    static List<String> collectTexts(List<Object> values) {
        return values.stream()
            .<String>mapMulti(TextEmitter::emitText)
            .toList();
    }
}
```

If `value` is not a `String`, the method exits at `return`. If execution continues past the `if` statement, it means `value` matched `String`, so the variable `text` is valid for the rest of the method.

This pattern is called a guard clause. It moves unsuitable cases out of the main processing path and reduces nesting depth.

## 7. Scope of a Pattern Variable

A pattern variable does not have the same scope as a variable declared at the top of a method. Java uses flow scoping: the variable can only be referenced at locations where the compiler determines with certainty that the pattern matched.

Some practical rules:

- Inside the body of `if (value instanceof String text)`, the variable `text` can be used.
- In the expression `value instanceof String text && condition(text)`, the variable can be used on the right-hand side of `&&`.
- With `if (!(value instanceof String text)) return;`, the variable can be used after the `if` statement, because execution continues only when the pattern matched.
- A pattern variable cannot be used in a position where the condition might not have matched.

In particular, do not write a condition using a pattern variable on the right-hand side of `||` assuming the variable always exists:

```java
// Invalid: when the left-hand side is false, text has not been created.
if (value instanceof String text || text.isBlank()) {
    // ...
}
```

With `||`, the right-hand side may be evaluated when the left-hand side is false. At that point, the pattern did not match and the variable `text` is not available for use. Use `&&` when the subsequent condition only makes sense after the pattern has matched.

## 8. When Should You Use filter Combined with map?

If the goal is simply to keep elements of one type with no extra emission logic, `filter` combined with `map` is also a clear way to write it:

```java
import java.util.List;

List<Object> values = List.of("Java", 16, "Stream");

List<String> texts = values.stream()
    .filter(String.class::isInstance)
    .map(String.class::cast)
    .toList();
```

Here:

- `filter(String.class::isInstance)` keeps elements that are strings.
- `map(String.class::cast)` changes the element type of the Stream to `String`.

This works well when filtering a single type. However, a pattern variable declared inside `filter`'s lambda does not automatically carry over into the lambda of the next `map` operation. Each lambda has its own scope.

With `mapMulti`, type checking, using the pattern variable, and emitting results are placed in the same mapper. This is helpful when there are multiple type branches, type-specific transformations are needed, or one element can produce multiple results.

| Need | Usually suitable style |
|---|---|
| Only keep elements of a single type | `filter` + `map` |
| Filter types and handle multiple branches in the same callback | `mapMulti` + pattern matching |
| One matched element can emit multiple values | `mapMulti` |
| Transformation naturally creates a nested Stream | `flatMap` |

Choose the operation that expresses intent most clearly. There is no need to use `mapMulti` just to replace a simple filter.

## 9. One Matched Type Can Emit Multiple Results

Pattern matching only checks the type and provides a variable referencing the object. After that, the mapper decides how many results to emit.

For example, a string can emit both its normalized original value and its uppercase version:

```java
import java.util.List;

List<Object> values = List.of(
    "Java",
    16,
    "Stream"
);

List<String> variants = values.stream()
    .<String>mapMulti((value, emit) -> {
        if (value instanceof String text) {
            String normalized = text.trim();

            if (!normalized.isEmpty()) {
                emit.accept(normalized);
                emit.accept(normalized.toUpperCase());
            }
        }
    })
    .toList();
```

Result:

```text
[Java, JAVA, Stream, STREAM]
```

Each valid string emits two results. The integer does not match the pattern and emits nothing. This is the key synergy: `instanceof` determines how to handle an element based on its type; `mapMulti` determines the count and content of the output.

## 10. Handling null and Unmatched Data Types

The expression `null instanceof String text` always evaluates to `false`. Therefore, the pattern variable is not created and the branch body does not run. You do not need a separate null check just to guard the `instanceof` check.

Example:

```java
import java.util.Arrays;
import java.util.List;

List<Object> values = Arrays.asList(
    "Java",
    null,
    16,
    "Stream"
);

List<String> texts = values.stream()
    .<String>mapMulti((value, emit) -> {
        if (value instanceof String text) {
            emit.accept(text);
        }
    })
    .toList();
```

`Arrays.asList` is used in this example because it allows null elements; `List.of` does not accept null.

Pattern matching checks the type, not business validity of the content. An empty string still matches `String`; if you do not want empty strings, add `!text.isBlank()` or a condition suited to your requirements.

## 11. Syntax Limitations to Remember in Java 16

In Java 16, pattern matching for `instanceof` became a standard feature. The type pattern syntax has the form:

```java
if (value instanceof String text) {
    // use text as a String
}
```

Java 16 does not yet have record patterns to deconstruct a record's components directly inside `instanceof`. Therefore, with records, check the type first and then call accessors on the pattern variable:

```java
record User(String name, int age) {}

class UserExample {
    static void inspect(Object value) {
        if (value instanceof User user) {
            String name = user.name();
            int age = user.age();
        }
    }
}
```

This approach uses records and `instanceof` pattern matching that are stable in Java 16. When code needs Java 16 compatibility, retrieve record components via accessors like `user.name()` and `user.age()`; record pattern syntax belongs to newer Java versions.

## 12. Stream Behavior and Usage Notes

`mapMulti` is an intermediate operation, so the mapper runs only when a terminal operation consumes the pipeline, such as `toList()`, `count()`, or `findFirst()`. Placing pattern matching inside the mapper does not change this lazy behavior.

When a Stream runs in parallel, mappers for different source elements may be invoked concurrently. Keep type checking and result generation independent per element; avoid updating shared mutable collections or relying on the execution order of mappers.

A pattern variable is merely a local reference variable for the matched value. Do not store it in shared state to control other processing passes. Emit data via the Consumer and let downstream Stream operations handle processing or collecting the results.

## 13. Common Mistakes

**Checking instanceof and still casting manually.** When using `value instanceof String text`, the variable `text` already has type `String`. There is no need to write `(String) value`.

**Using a pattern variable outside its valid scope.** A pattern variable can only be used where Java determines with certainty that the pattern matched. Place logic inside the `if` body, on the right-hand side of `&&`, or after a guard clause ending with `return`.

**Using `||` instead of `&&` when the right-hand side needs the pattern variable.** The right-hand side of `||` can run when the pattern has not matched. Use `&&` for additional conditions that depend on the pattern variable.

**Forgetting to specify the output type.** With a source Stream of `Stream<Object>` and desired string results, `.<String>mapMulti` clarifies type `R` and the Consumer type.

**Using mapMulti for simple filtering.** If you only need to keep one type with no extra emission logic, `filter` combined with `map` can be more concise.

**Assuming instanceof also validates content.** An empty string is still a `String`. Add business conditions after the pattern matches.

**Using syntax from newer Java versions.** For Java 16, use type patterns such as `instanceof User user`; record patterns are not part of Java 16 syntax.

## 14. Key Takeaways

- Pattern matching for `instanceof` was finalized in Java 16.
- The syntax `value instanceof String text` both checks the type and declares a pattern variable.
- In `mapMulti`, unmatched elements can emit no results; matched elements can emit one or more values.
- A pattern variable is scoped according to control flow, not the entire method.
- Use `&&` to check extra conditions on the pattern variable; use guard clauses with `return` to reduce nesting.
- Use `filter` + `map` when simply filtering a single type; use `mapMulti` when multiple branches or multiple results are needed.
- Checking a type does not mean checking valid data; add business conditions as needed.
- For Java 16 code, use type patterns for `instanceof`; do not use record patterns from newer versions.

Combining pattern matching with `mapMulti` helps process Streams containing multiple data types in a type-safe and readable way. The pattern variable provides the matched object, while `mapMulti`'s Consumer lets you emit exactly the results the pipeline needs.
