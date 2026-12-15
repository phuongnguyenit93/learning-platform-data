# Official type patterns since Java 16 and the `instanceof` syntax with a variable

## 1. Background: why does `instanceof` need type patterns?

In Java, `instanceof` has traditionally been used to check whether an object is an instance of a specific reference type. Before Java 16, after checking the type, developers usually had to **cast manually** to invoke methods of that type:

```java
static int lengthOf(Object value) {
    if (value instanceof String) {
        String text = (String) value;
        return text.length();
    }
    return 0;
}
```

Starting in **Java 16**, *pattern matching for `instanceof`* became an official feature (JEP 394). The **type pattern** syntax combines the type check and the declaration of a typed variable:

```java
static int lengthOf(Object value) {
    if (value instanceof String text) {
        return text.length();
    }
    return 0;
}
```

The variable `text` has type `String`, so no `(String) value` cast is needed. This mechanism continues to be supported in modern Java and does not require enabling preview mode. Its main benefits are reducing boilerplate code, clarifying the type-check condition, and letting the compiler enforce where the variable can be safely used.

## 2. Syntax and meaning of a type pattern

```java
expression instanceof ReferenceType variableName
```

Example:

```java
Object input = "Java 16";

if (input instanceof String message) {
    System.out.println(message.toUpperCase()); // JAVA 16
}
```

In the expression `input instanceof String message`:

1. `input` is the value being tested.
2. `String` is the reference type to match; an appropriate class or interface type may be used.
3. `message` is the **pattern variable**: a variable that can only be used in places where the compiler determines the match has succeeded.

If `input` is a non-`null` `String`, the condition is true and `message` refers to that same object, with static type `String`. If it does not match, the condition is false and there is no valid `message` value to use. A pattern variable **does not create a new object** and does not convert its contents.

Example with an interface:

```java
static int characterCount(Object value) {
    if (value instanceof CharSequence sequence) {
        return sequence.length();
    }
    return 0;
}
```

Here, `sequence` has static type `CharSequence`, so only members permitted by that type may be called, even though the runtime object may be a `String` or another class implementing `CharSequence`.

## 3. Control-flow-based variable scope (*flow scoping*)

A pattern variable does not simply exist throughout the entire block containing the `if` statement. Java analyzes conditional branches to determine where the variable has **definitely matched**.

### 3.1. Using in the matching branch

```java
static void printText(Object value) {
    if (value instanceof String text) {
        System.out.println(text.strip()); // Valid
    } else {
        System.out.println("Not a string");
        // text is not available here.
    }
}
```

The variable `text` is usable in the `if` branch when the condition is true; it is not usable in the `else` branch, because that branch executes when the check fails to match.

### 3.2. Combining with `&&` (short-circuit evaluation)

```java
static boolean hasLongName(Object value) {
    return value instanceof String name && name.length() >= 5;
}
```

The `&&` operator evaluates the right-hand side only when the left-hand side is true. Therefore, at `name.length()`, the compiler knows `name` has been assigned a valid `String` value.

Conversely, the following snippet **does not compile**:

```java
// WRONG: if the left-hand side is false, the right-hand side can still be evaluated,
// while 'name' has not matched yet.
if (value instanceof String name || name.isBlank()) {
    // ...
}
```

Do not memorize mechanically that `||` is always forbidden: the real question is whether control flow proves the variable has matched at the point of use. For example, with a negated condition below, the variable can still be used validly.

### 3.3. Negating the condition and early return

```java
static String normalize(Object value) {
    if (!(value instanceof String text)) {
        return "";
    }

    // The remaining path guarantees 'value' matched String.
    return text.strip();
}
```

Because the non-matching branch executes `return`, the remainder of the method runs only when `text` exists. This style is often useful when validating inputs.

Negation can be combined with `||`:

```java
static boolean isNonBlankText(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return false;
    }
    return true;
}
```

On the right-hand side of `||`, evaluation occurs only when the left-hand side is false; that means `value instanceof String text` has matched. The compiler therefore allows calling `text.isBlank()`.

## 4. `null` and type limitations to keep in mind

### 4.1. `null` does not match a type pattern

```java
Object value = null;

if (value instanceof String text) {
    System.out.println(text.length()); // Does not run
} else {
    System.out.println("No match");    // Runs
}
```

`null instanceof String text` evaluates to `false`, just like the traditional `instanceof` operator. The check itself does not throw `NullPointerException`. However, when using `value` in other operations (such as `value.getClass()`), you still need to handle `null` yourself.

### 4.2. Cannot directly test erased generic types

Because of *type erasure*, a non-reifiable parameterized type such as `List<String>` cannot be used as the target of an `instanceof` check for a value of type `Object`:

```java
Object raw = java.util.List.of("Java", "16");

// WRONG: cannot fully check List<String> at runtime.
// if (raw instanceof java.util.List<String> items) { ... }

// RIGHT: check List<?> and then check each element if needed.
if (raw instanceof java.util.List<?> items) {
    for (Object item : items) {
        if (item instanceof String text) {
            System.out.println(text);
        }
    }
}
```

The pattern `List<?> items` confirms that the object is a `List`; it **does not guarantee** that every element is a `String`. Always check elements before using them as a specific type.

### 4.3. Avoid checking a type already guaranteed by the static type

The compiler rejects an `instanceof` type pattern when the static type of the expression is already a subtype of the pattern type, because the match no longer provides a meaningful type check:

```java
String greeting = "Hello";

// WRONG at compile time:
// if (greeting instanceof String text) { ... }

// RIGHT: use the variable that already has type String directly.
System.out.println(greeting.length());
```

From Java 16 onward, a pattern variable is no longer implicitly `final`; it can be reassigned within its valid scope. Even so, keeping the variable's meaning unchanged after the match usually makes the code easier to read:

```java
if (value instanceof String text) {
    String trimmed = text.strip(); // A new variable expresses the processing step clearly.
    System.out.println(trimmed);
}
```

## 5. Complete example: normalizing how input data is described

When receiving data at a system boundary as `Object`, type patterns make it easy to handle each type without manual casting:

```java
import java.util.List;

public class InstanceofPatternDemo {
    static String describe(Object value) {
        if (value == null) {
            return "No data";
        }
        if (value instanceof String text) {
            return "String: " + text.strip();
        }
        if (value instanceof Integer number) {
            return "Integer: " + number;
        }
        if (value instanceof List<?> items) {
            return "List with " + items.size() + " elements";
        }
        return "Other type: " + value.getClass().getSimpleName();
    }

    public static void main(String[] args) {
        System.out.println(describe("  Java 16  "));
        System.out.println(describe(42));
        System.out.println(describe(List.of("record", "instanceof")));
        System.out.println(describe(null));
    }
}
```

Output:

```text
String: Java 16
Integer: 42
List with 2 elements
No data
```

This example uses only APIs and syntax that are stable in Java 16: `String.strip()` has been available since Java 11, `List.of()` since Java 9, and `instanceof` with type patterns became an official feature in Java 16.

## 6. When should you use it?

| Scenario | How to apply |
| --- | --- |
| Handling an `Object` value from an API, adapter, or input data | Check the type and bind the variable immediately with `instanceof T name`. |
| Checking a type along with a condition on its contents | Use `&&` so the secondary condition runs only after the type matches. |
| Validating input at the start of a method | Use negation and early `return`/`throw`, then use the pattern variable along the valid path. |
| Handling a list with unknown element types | Match `List<?>` and then check each element individually. |
| Repeatedly branching across many types in a hierarchy you designed | Consider calling polymorphic methods on an interface/base class to keep the design extensible. |

**Remember:** `value instanceof String text` both checks the type and provides the variable `text`; the variable is usable only where the compiler proves the match occurred. It is this *flow scoping* rule that makes the core difference compared to `instanceof` followed by manual casting.
