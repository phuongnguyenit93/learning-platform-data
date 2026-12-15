# Behavior when the source object is `null`

## 1. `null` does not match a type pattern

In Java, a reference variable can point to no object and hold the value `null`. When using pattern matching for `instanceof` standardized since Java 16, the value `null` **does not match any type pattern**:

~~~java
Object value = null;

if (value instanceof String text) {
    System.out.println(text.length()); // Not executed
} else {
    System.out.println("No match");
}
~~~

The expression `value instanceof String text` evaluates to `false`. The `else` branch is executed and the variable `text` is not bound. The check itself does not throw `NullPointerException`.

This rule is the same as the traditional `instanceof` check:

~~~java
Object value = null;

System.out.println(value instanceof String); // false
~~~

It is important not to confuse checking the type with calling a method on the source variable. `instanceof` handles `null`, whereas expressions such as `value.toString()` or `value.getClass()` still throw `NullPointerException` if `value` is `null`.

## 2. A pattern variable exists only when the match succeeds

In the expression:

~~~java
if (value instanceof String text) {
    System.out.println(text.length());
}
~~~

Java allows using `text` only where control flow guarantees the pattern has matched. That simultaneously guarantees:

- `value` is not `null`.
- The referenced object matches the `String` type.
- `text` has static type `String` and refers to the matched object.

Therefore, inside the `if` branch, there is no need to check `text != null` again. If the source is `null`, the condition is already false and the body does not run.

The following example is invalid because `text` is not in scope after the `if` statement:

~~~java
Object value = null;

if (value instanceof String text) {
    System.out.println(text.length());
}

// Invalid: text is not declared on this path.
// System.out.println(text);
~~~

No `text` variable holding `null` is created when the pattern fails. A pattern variable has meaning only on paths where the match has been confirmed.

## 3. Distinguishing `null` from an object of the wrong type

If you only need to check whether the input is a string, a single pattern is enough:

~~~java
static void printText(Object value) {
    if (value instanceof String text) {
        System.out.println(text);
    } else {
        System.out.println("Not a String");
    }
}
~~~

In this example, the `else` branch can be reached for two reasons: the source is `null`, or the source is an object of another type. If business logic needs to distinguish the two cases, check `null` separately:

~~~java
static String describe(Object value) {
    if (value == null) {
        return "No value";
    }

    if (value instanceof String text) {
        return "String: " + text;
    }

    return "Other type: " + value.getClass().getSimpleName();
}
~~~

Sample output:

~~~java
System.out.println(describe(null));       // No value
System.out.println(describe("Java"));     // String: Java
System.out.println(describe(16));         // Other type: Integer
~~~

This ordering makes the code clearly show three cases: no data, data of the expected type, and data of another type. After the `null` check branch, calling `value.getClass()` is safe on the remaining path.

You can also place the pattern check before checking `null`:

~~~java
static String describe(Object value) {
    if (value instanceof String text) {
        return "String: " + text;
    }
    if (value == null) {
        return "No value";
    }
    return "Other type: " + value.getClass().getSimpleName();
}
~~~

Which order is easier to read depends on the processing goal. Both are safe because `instanceof` does not throw an exception on a `null` source.

## 4. Using a pattern to reject both `null` and wrong types

When a method accepts only one input type, you can negate the pattern for an early return:

~~~java
static int countCharacters(Object value) {
    if (!(value instanceof CharSequence text)) {
        return 0;
    }

    return text.length();
}
~~~

The negated condition is true when:

- `value` is `null`, because `null instanceof CharSequence text` is `false`.
- `value` is an object that does not implement `CharSequence`.

In both cases, the method returns early. If execution proceeds to `text.length()`, the pattern has definitely matched. This is a concise style when `null` and the wrong type are handled identically.

If the two cases require different messages, split the branches:

~~~java
static int countCharacters(Object value) {
    if (value == null) {
        throw new IllegalArgumentException("Value must not be null");
    }

    if (!(value instanceof CharSequence text)) {
        throw new IllegalArgumentException("Value must be text");
    }

    return text.length();
}
~~~

After the second check, every continuing path has a valid `text` variable. This approach is helpful when an API needs to state clearly why an input was rejected.

## 5. Combining with logical operators and short-circuit evaluation

### 5.1. Using `&&`

The right-hand side of `&&` is evaluated only when the left-hand side is true. Therefore, the pattern variable can be used safely in the subsequent condition:

~~~java
static boolean isUsefulText(Object value) {
    return value instanceof String text
            && !text.isBlank()
            && text.length() <= 100;
}
~~~

If `value` is `null`, the first operand returns `false`; the remaining operands are not evaluated. There is no `isBlank()` call on a null reference.

### 5.2. Using `||` with negation

You can reject a null source, wrong type, or blank string in a single condition:

~~~java
static boolean isAcceptedText(Object value) {
    if (!(value instanceof String text) || text.isBlank()) {
        return false;
    }
    return true;
}
~~~

When `value` is `null`, the pattern fails, the negated expression becomes `true`, and the right-hand side of `||` is not evaluated. When the pattern matches, the left-hand side becomes `false`, so Java evaluates `text.isBlank()`. At that point, `text` is guaranteed not to be null.

Do not write the following condition:

~~~java
// Invalid: if the check on the left fails,
// the right-hand side could still be evaluated when the pattern has not matched.
if (value instanceof String text || text.isBlank()) {
    // ...
}
~~~

When using `||`, you must examine the path where the left-hand side is false. You may use the pattern variable on the right-hand side only if that condition itself proves the pattern matched.

## 6. Comparing type patterns with traditional casting when the source is `null`

Casting a `null` value to a compatible reference type does not throw an exception by itself:

~~~java
Object value = null;
String text = (String) value;

System.out.println(text == null); // true
// text.length();                // Throws NullPointerException
~~~

This differs from a type pattern:

~~~java
Object value = null;

if (value instanceof String text) {
    // Does not run; the pattern does not create a text variable with value null.
    System.out.println(text.length());
}
~~~

The two approaches serve different purposes:

| Syntax | Behavior when the source is `null` |
| --- | --- |
| `value instanceof String` | Returns `false` |
| `value instanceof String text` | Returns `false`; the pattern variable is not bound |
| `String text = (String) value` | Cast succeeds and assigns `null` to `text` |
| `text.length()` when `text == null` | Throws `NullPointerException` |

A type pattern is convenient when you only want to process a value after confirming it is both the right type and non-null. If you need to keep a nullable value for later handling, a reference cast may still be valid, but you must check for null before calling members.

## 7. Avoid re-invoking a source expression that may return `null`

A pattern evaluates the source expression only at the point where it appears. If the source is a method call, store its result when you need to reuse it:

~~~java
static Object loadValue() {
    return Math.random() > 0.5 ? "Java" : null;
}

static void printLoadedValue() {
    Object value = loadValue();

    if (value instanceof String text) {
        System.out.println(text.toUpperCase());
    } else {
        System.out.println("No string to process");
    }
}
~~~

The variable `value` preserves the exact result that was received. If you write `loadValue() instanceof String text` and call `loadValue()` again elsewhere, the subsequent call may return a different result, especially when the method reads changing data or has side effects. Saving the result ensures the check and the processed data belong to the same retrieval.

## 8. Key points to remember when handling null

- `null instanceof T variable` always evaluates to `false`; the check does not throw `NullPointerException`.
- A pattern variable can only be used on paths where the match succeeded, so that variable cannot be `null` within the guaranteed scope.
- If `null` and the wrong type share the same handling, a single pattern or guard clause can cover both.
- If you need a separate message or behavior for `null`, check `value == null` explicitly.
- `instanceof` is safe with a null source, but calling methods or accessing members directly on a null source can still throw `NullPointerException`.

Understanding this behavior helps you use pattern matching for `instanceof` safely at data-entry boundaries, where values may be null or have unexpected types. The rules above belong to the stable syntax introduced in Java 16 and continue to apply in modern Java.
