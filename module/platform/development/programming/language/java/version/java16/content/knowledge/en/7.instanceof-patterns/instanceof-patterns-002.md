# Combining type check, type conversion, and variable declaration in one expression

## 1. One expression, three related tasks

When handling a value of a general type such as `Object`, a program often needs to know what actual type the object has before calling members specific to that type. Since Java 16, *pattern matching for `instanceof`* lets you write the type check and declare a variable receiving the matched value in a single expression:

```java
Object value = "Java";

if (value instanceof String text) {
    System.out.println(text.toUpperCase());
}
```

In `value instanceof String text`, Java performs these closely related actions:

1. Checks whether `value` can match the reference type `String`.
2. If it matches, provides the variable `text` with static type `String`, referring to the exact same object that was tested.
3. Allows `text` to be used in places where control flow guarantees the match succeeded.

The `instanceof` expression still evaluates to a `boolean`. The `String text` part is a *type pattern*: it describes the type to match and the variable name bound upon a successful match. This is not object creation or conversion of contents into a new object.

This feature was standardized in Java 16 by JEP 394 and is no longer a preview feature. This stable syntax continues to work in modern Java versions.

## 2. Moving from check-then-cast to a type pattern

Before Java 16, the same operation usually had to be written in two steps:

```java
static String display(Object value) {
    if (value instanceof String) {
        String text = (String) value;
        return text.strip();
    }
    return "Not a string";
}
```

Both the check and the cast repeat the `String` type. With a type pattern, this can be combined into:

```java
static String display(Object value) {
    if (value instanceof String text) {
        return text.strip();
    }
    return "Not a string";
}
```

| Aspect | Old style | Type pattern style |
| --- | --- | --- |
| Type check | `value instanceof String` | `value instanceof String text` |
| Obtaining a typed variable | `(String) value` | Variable `text` declared directly in the pattern |
| Where it is used | After the manual cast | Within the scope where the match is guaranteed |
| Coding risk | Possible to repeat the wrong type or cast the wrong value | The compiler checks pattern validity and variable scope |

Type patterns reduce repetition and clarify the link between the check and the variable to be used. Explicit casts still have their place in Java, but when the goal is to check a type and then use the value as that type, a pattern is usually easier to read.

## 3. Using pattern variables in conditional expressions

A pattern variable is available only where Java can prove it has been initialized. This rule is called *flow scoping*: variable scope is determined by the paths of control flow.

### 3.1. Inside an `if` branch

```java
static void printValue(Object value) {
    if (value instanceof String text) {
        System.out.println("Length: " + text.length());
    } else {
        System.out.println("Value is not a String");
    }
}
```

In the `if` branch, the condition is true, so `text` definitely refers to a `String`. The `else` branch runs when the match fails, so `text` cannot be used in that branch.

### 3.2. Combining conditions with `&&`

```java
static boolean isLongText(Object value) {
    return value instanceof String text && text.length() >= 10;
}
```

`&&` evaluates the right-hand side only when the left-hand side is true. Therefore, if Java evaluates `text.length()`, the `String text` match has already succeeded. This is a concise way to write cases that check the type and then inspect the contents.

Multiple conditions can be chained after the pattern:

```java
static boolean isUsefulText(Object value) {
    return value instanceof String text
            && !text.isBlank()
            && text.length() <= 100;
}
```

Later conditions are evaluated only when earlier ones are true; `text` is used safely in both right-hand operands.

### 3.3. Combining negation and `||`

Sometimes you need to return early if the value is not the right type or fails a requirement:

```java
static String cleanText(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return "";
    }

    return text.strip();
}
```

The right-hand side of `||` is evaluated only when the left-hand side is false. That means `value instanceof String text` was true, so `text` can be used in `text.isBlank()`. If it is not a string, the `if` branch returns immediately; the rest runs only with a type-valid string.

A pattern variable cannot be placed in arbitrary positions within a logical expression. The following example does not compile:

```java
// WRONG: the right-hand side can run when the left-hand check fails.
if (value instanceof String text || text.isBlank()) {
    // ...
}
```

When using `||`, examine the case where the left-hand side is false: if that case does not guarantee the pattern matched, the variable cannot be used on the right-hand side.

### 3.4. Using in a ternary conditional expression

A pattern variable can also be used in the true branch of the `?:` operator:

```java
static String label(Object value) {
    return value instanceof String text
            ? text.strip()
            : String.valueOf(value);
}
```

The branch after `?` is chosen only when the `instanceof` expression is true, so `text` is valid in that branch. The branch after `:` may not use `text`, because it corresponds to the case where the pattern did not match.

### 3.5. Validating input and using it in the rest of the method

```java
static int countCharacters(Object value) {
    if (!(value instanceof CharSequence sequence)) {
        throw new IllegalArgumentException("A text-like value is required");
    }

    return sequence.length();
}
```

After the `if` statement, all continuing paths have passed the check. If the pattern does not match, the method throws an exception and terminates. This style keeps the main processing logic from needing an extra level of nesting.

## 4. The pattern type must be compatible with the expression type

Not every pair of types can be placed next to each other in `instanceof`. The static type of the expression and the reference type in the pattern must have a compatible relationship so the check makes sense.

### 4.1. Checking a specific type from `Object`

```java
Object value = "Hello";

if (value instanceof String text) {
    System.out.println(text.length());
}
```

`Object` can refer to a `String`, so the check is valid. At runtime, the outcome depends on the actual object that `value` refers to.

### 4.2. Do not re-check a type that is already certain

```java
String title = "Java";

// Invalid: with static type String, the String pattern always matches.
// if (title instanceof String text) {
//     System.out.println(text);
// }

System.out.println(title.length());
```

The compiler rejects certain always-true patterns because the check cannot alter execution flow. Use the variable directly when its type is already specific enough.

Another case is checking a `final` class against an interface it does not implement. For example, a variable of type `String` cannot match `Runnable`; `String` is a `final` class and does not implement that interface. The static type and inheritance/implementation relationships determine whether the check is feasible.

### 4.3. Matching interfaces or arrays

```java
static int sizeOf(Object value) {
    if (value instanceof CharSequence sequence) {
        return sequence.length();
    }
    if (value instanceof byte[] bytes) {
        return bytes.length;
    }
    return 0;
}
```

`CharSequence` lets you handle multiple text-representing classes, while `byte[]` is a reference array type that can be checked directly. The pattern variable has the exact type declared in the pattern.

### 4.4. Generics must use a runtime-checkable type

Java erases generic type arguments at runtime (*type erasure*). Because of this, you cannot directly check a specific parameterized type like `List<String>`:

```java
Object value = java.util.List.of("Java", "Pattern");

// Invalid: List<String> is not a reifiable type.
// if (value instanceof java.util.List<String> texts) { ... }

// Valid: List<?> is a runtime-checkable type.
if (value instanceof java.util.List<?> items) {
    for (Object item : items) {
        if (item instanceof String text) {
            System.out.println(text.toUpperCase());
        }
    }
}
```

`List<?> items` only confirms that the value is a list. It does not assert that all elements are strings. If you need to handle each element as a `String`, check the elements individually.

### 4.5. Type patterns in stable syntax use reference types

The `instanceof` type pattern introduced in Java 16 applies to reference types, such as classes, interfaces, and arrays. Do not write primitive-type patterns such as `instanceof int number` within the stable syntax scope of this lesson. When you need to handle a primitive value through `Object`, remember that Java uses its corresponding wrapper class, such as `Integer`.

## 5. A pattern variable does not persist just by storing the boolean result

A common misconception is thinking that after storing the result of `instanceof` in a boolean variable, Java remembers the link between that result and the pattern variable:

```java
static void example(Object value) {
    // Invalid: the pattern variable is not in scope in the following statement.
    // boolean isText = value instanceof String text;
    // if (isText) {
    //     System.out.println(text.length());
    // }
}
```

The compiler analyzes control flow at the pattern expression; it does not infer that an arbitrary boolean variable always represents the outcome of that expression. Place the pattern directly in the condition where the variable is needed:

```java
static void example(Object value) {
    if (value instanceof String text) {
        System.out.println(text.length());
    }
}
```

A pattern variable is also a local variable with a concrete type. In Java 16, it is not `final` by default, but reassigning it often makes the variable's meaning harder to track. If you need a normalized or transformed value, create a new variable:

```java
if (value instanceof String text) {
    String normalized = text.strip().toLowerCase();
    System.out.println(normalized);
}
```

## 6. Practical example: handling multi-type input data

A method accepting `Object` can use type patterns to route processing by data type. The example below uses common reference types and handles `null` separately:

```java
import java.util.List;

public class ValueFormatter {
    static String format(Object value) {
        if (value == null) {
            return "(no data)";
        }

        if (value instanceof CharSequence text && !text.toString().isBlank()) {
            return "Text: " + text.toString().strip();
        }

        if (value instanceof Number number) {
            return "Number: " + number;
        }

        if (value instanceof List<?> items) {
            return "List: " + items.size() + " elements";
        }

        return "Unsupported type: " + value.getClass().getSimpleName();
    }

    public static void main(String[] args) {
        System.out.println(format("  Java 16  "));
        System.out.println(format(new StringBuilder("Pattern")));
        System.out.println(format(42));
        System.out.println(format(List.of("record", "stream")));
        System.out.println(format(null));
    }
}
```

Output:

```text
Text: Java 16
Text: Pattern
Number: 42
List: 2 elements
(no data)
```

This example illustrates three key points: a pattern can match an interface like `CharSequence`; a secondary condition can use the newly declared variable; and `List<?>` makes no assumptions about the type of each element. All APIs in the example existed before or in Java 16, while the type pattern syntax has been an official feature since Java 16.

## 7. Choosing the right place for type patterns

| Need | Preferred style |
| --- | --- |
| Check a general value and call members of a concrete type | `value instanceof T item` |
| Check a type and a condition on its contents | `value instanceof T item && condition(item)` |
| Reject unsuitable types at the start of a method | `if (!(value instanceof T item)) return;` |
| Choose one of two ways to produce a result | Use the pattern in the true branch of `?:` |
| Check a generic list | Use `List<?> item`, then check elements if needed |
| Multiple classes providing the same behavior | Consider an interface and polymorphism instead of repeatedly branching on types |

Type patterns fit well at boundaries where a program receives general-purpose data, integrates multiple types, or needs to handle variants of a value. If a system frequently has to ask which class an object belongs to in order to decide behavior, a polymorphic design using interfaces or base classes can express intent better.

**Core takeaway:** `value instanceof T item` combines a type check with binding a variable of type `T`. The compiler permits using the variable only where control flow guarantees the pattern matched; thus you can skip manual casting while keeping type checking safe.
