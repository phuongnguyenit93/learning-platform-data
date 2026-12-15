# Combining instanceof with && to further inspect cast data

Java 16 finalized pattern matching for `instanceof`. This syntax lets you check a type and create a variable of the corresponding type in the same expression. When combined with the `&&` operator, a program can further inspect the data through the pattern variable without writing an explicit cast.

In the Java 16 module, pattern matching for `instanceof` is a language improvement that remains useful in modern Java, alongside `record` and the Stream APIs. This lesson focuses on how to use `&&` to sequentially validate a type-matched value, including `null` handling, condition ordering, and practical examples. The syntax presented is standardized and requires no preview features.

## 1. Syntax for combining `instanceof` and `&&`

Basic pattern:

```java
if (value instanceof String text && text.length() >= 5) {
    System.out.println(text.toUpperCase());
}
```

The expression has two parts:

- `value instanceof String text` checks whether the value is a `String`. When it matches, the pattern variable `text` is created with static type `String`.
- `text.length() >= 5` is the subsequent condition. It is evaluated only after the type check on the left-hand side is true.

Therefore, inside the right-hand side and the `if` body, the compiler knows `text` is a `String`. There is no need to write `(String) value` to call `length()` or `toUpperCase()`.

Pattern matching does not alter the original object and does not create a copy of the string. A pattern variable is a local variable referencing the tested value, with a type the compiler can verify.

## 2. Why does `&&` make further inspection safe?

`&&` is the short-circuit AND operator. Java evaluates the expression from left to right:

1. Evaluate the left-hand side.
2. If the left-hand side is false, the whole expression is already `false`; Java skips the right-hand side.
3. If the left-hand side is true, Java evaluates the right-hand side.
4. Only when all sides are true does the `if` body execute.

With the pattern `value instanceof String text`, this sequence provides the necessary guarantee: the right-hand side runs only after the pattern matches and `text` has been assigned.

```java
static void printText(Object value) {
    if (value instanceof String text && text.contains("Java")) {
        System.out.println("Contains Java: " + text);
    }
}
```

If `value` is a number or a non-`String` object, the right-hand side is not called. Only if `value` is a `String` does Java call `contains` on `text`.

## 3. Chaining multiple conditions with `&&`

You can chain multiple conditions to confirm the type first, then inspect individual properties of the data:

```java
static void validateCommand(Object value) {
    if (value instanceof String command
            && !command.isBlank()
            && command.startsWith("deploy:")
            && command.length() <= 80) {
        System.out.println("Valid command: " + command.strip());
    } else {
        System.out.println("Invalid command");
    }
}
```

The conditions are checked in order:

1. The value must be a `String` to bind the variable `command`.
2. The string must not be empty or whitespace-only.
3. The string must start with the prefix `deploy:`.
4. The string length must not exceed 80 characters.

Each subsequent operand is evaluated only when all preceding operands are true. Hence, `command` can be used throughout the conditions after the type check and inside the `if` body.

Condition ordering also reflects a logical validation order: put the type check first, then call methods specific to that type. If `command.startsWith(...)` were placed before the `instanceof` check, `command` would not yet be declared and the program would not compile.

## 4. Handling `null` without a separate check

An `instanceof` expression returns `false` when its operand is `null`. Combined with short-circuiting of `&&`, this avoids calling methods on a null value:

```java
static boolean isNonBlankText(Object value) {
    return value instanceof String text && !text.isBlank();
}
```

If `value` is `null`, the first check returns `false`, so `text.isBlank()` is not evaluated. If `value` is not a `String`, the result is the same. Only a non-`null` string proceeds to the next condition.

Therefore, in this pattern, checking `value != null` before `instanceof` is redundant:

```java
// No need to add value != null.
if (value instanceof String text && !text.isEmpty()) {
    System.out.println(text);
}
```

This does not mean every method call is automatically null-safe. Safety comes from placing the type check on the left-hand side and using `&&` so Java skips the right-hand side when the pattern does not match.

## 5. Distinguishing `&&` from `&`

When working with boolean conditions, you must use `&&` for sequential validation. `&&` skips the right-hand side if the left-hand side is false. The `&` operator on booleans always evaluates both sides, so it does not provide the short-circuit guarantee required for this pattern.

```java
if (value instanceof String text && text.length() > 0) {
    System.out.println(text);
}
```

In the example above, `text.length()` is evaluated only when `instanceof` is true. Do not replace `&&` with `&` expecting the same behavior. Beyond the evaluation difference, flow scoping rules for pattern variables are also designed for locations where the expression's outcome proves the pattern has matched.

## 6. Using patterns with interface types and collections

Patterns do not apply only to concrete classes like `String`. You can check an interface type and then use the methods declared by that interface:

```java
static void printSequence(Object value) {
    if (value instanceof CharSequence sequence
            && sequence.length() > 0) {
        System.out.println(sequence.charAt(0));
    }
}
```

Here, `sequence` has static type `CharSequence`, so you can only call methods declared in `CharSequence`, such as `length()` and `charAt()`.

For generic collections, use a type checkable at runtime such as `List<?>`:

```java
import java.util.List;

static void printFirstItem(Object value) {
    if (value instanceof List<?> items && !items.isEmpty()) {
        Object first = items.get(0);
        System.out.println(first);
    }
}
```

`List<?>` allows confirming the object is a `List` without assuming a specific element type. Once the list is confirmed and non-empty, the program reads the first element.

You cannot use `instanceof List<String> items` to directly check the `String` type argument at runtime, because generic type arguments are removed by type erasure and `List<String>` is not a reifiable type. When you need to verify the type of individual elements, you must check the element separately, for example:

```java
static void printFirstString(Object value) {
    if (value instanceof List<?> items
            && !items.isEmpty()
            && items.get(0) instanceof String first) {
        System.out.println(first.toUpperCase());
    }
}
```

Each pattern has its own variable. The check `items.get(0) instanceof String first` is evaluated only after `items` is confirmed to be a list and non-empty; the `if` body runs only when the first element is also a `String`.

## 7. Limitations to keep in mind

- A pattern variable is usable only from the point where control flow proves the type check succeeded. In `A && B`, a variable declared in `A` can be used in `B` because `B` runs only when `A` is true.
- A pattern variable is not automatically present in the `else` branch of a compound condition. That branch can be reached because the type check was false or because a subsequent condition was false.
- Do not call target-type-specific methods before confirming the type. Put `instanceof` at the beginning of the condition chain.
- Right-hand operands may be skipped due to short-circuiting. Do not place side-effecting operations that must run in a right-hand operand where an earlier condition could cause them to be skipped.
- `&&` takes boolean expressions. A data-checking expression that does not return a boolean cannot be placed directly as an operand of this operator.

The following example illustrates why the pattern variable is not guaranteed in `else`:

```java
if (value instanceof String text && !text.isBlank()) {
    System.out.println(text);
} else {
    // Cannot use text here.
    // The condition could be false at instanceof or due to a blank string.
}
```

## 8. Complete example

```java
import java.util.List;

public class InstanceofAndAndDemo {

    static void printCommand(Object value) {
        if (value instanceof String command
                && !command.isBlank()
                && command.startsWith("deploy:")
                && command.length() <= 80) {
            System.out.println("Command: " + command.strip());
        } else {
            System.out.println("Invalid command");
        }
    }

    static void printFirstString(Object value) {
        if (value instanceof List<?> items
                && !items.isEmpty()
                && items.get(0) instanceof String first) {
            System.out.println(first.toUpperCase());
        }
    }

    public static void main(String[] args) {
        printCommand("deploy:service-a");
        printCommand("   ");
        printCommand(42);
        printCommand(null);

        printFirstString(List.of("java", 16));
        printFirstString(List.of(16, "java"));
        printFirstString(List.of());
    }
}
```

This can be compiled with JDK 16 or later. When using a newer JDK and wanting to check code against the Java 16 language level:

```bash
javac --release 16 InstanceofAndAndDemo.java
java InstanceofAndAndDemo
```

## 9. How to apply this in production code

- Write the `instanceof` check before conditions that need to call methods of the checked type.
- Use `&&` to chain type checking, implicit null checking, emptiness checks, length limits, or business rules.
- Order conditions from safe validation steps to deeper checks; low-cost and essential conditions should precede expensive ones.
- Rely on the pattern variable only on the right-hand side and in branches where the compiler determines the pattern has matched.
- For generic collections, use a wildcard like `List<?>` to check the container type, then check element types separately when needed.

Combining `instanceof` with `&&` clearly expresses a validation chain: first determine the runtime type, then inspect the data using operations appropriate for that type. Thanks to short-circuiting and flow scoping, the code avoids manual casts while preserving static type checking in Java 16 and modern Java versions.
