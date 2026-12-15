# Non-Null Fallback Values with Objects.requireNonNullElse

## 1. Purpose of requireNonNullElse

Java 9 adds the generic static method `Objects.requireNonNullElse(obj, defaultObj)` in the `java.util.Objects` class. This method selects a fallback value when the input value is `null`, while guaranteeing that the returned result is non-null.

Behavior rules:

- If `obj` is non-null, returns `obj` itself.
- If `obj` is `null`, returns `defaultObj` if the fallback value is non-null.
- If both `obj` and `defaultObj` are `null`, throws `NullPointerException`.

The method has the signature:

```java
public static <T> T requireNonNullElse(T obj, T defaultObj)
```

Both parameters share the same generic type `T`; the result has type `T`. This method is suitable when a program needs to choose a fallback value while still ensuring the final result is non-null.

## 2. Basic Example

Suppose an application receives a display name from configuration. If the configuration does not provide a name, the application uses a default string:

```java
import java.util.Objects;

public class RequireNonNullElseDemo {
    public static void main(String[] args) {
        String configuredName = "Ada";
        String displayName = Objects.requireNonNullElse(
                configuredName, "Guest");

        String missingName = null;
        String fallbackName = Objects.requireNonNullElse(
                missingName, "Guest");

        System.out.println(displayName);
        System.out.println(fallbackName);
    }
}
```

Compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all RequireNonNullElseDemo.java
java RequireNonNullElseDemo
```

Output:

```text
Ada
Guest
```

In the first case, the method returns `"Ada"`. In the second case, the input is `null`, so the method returns `"Guest"`.

## 3. Exact Null Rules

An important point is that `defaultObj` is only required to be non-null when `obj` is also null. If `obj` already has a value, the method returns that value without needing to use the fallback value.

```java
String name = Objects.requireNonNullElse("Ada", null);
System.out.println(name);
```

Output:

```text
Ada
```

Conversely, if both arguments are null, there is no valid value to return:

```java
Objects.requireNonNullElse(null, null);
```

This call throws `NullPointerException`. If you need to validate or report an error when required data is missing, you can use `Objects.requireNonNull(value)`; if you need a non-null fallback value, use `requireNonNullElse`.

Do not confuse this method with the null-coalescing operator in other languages. Java does not have a `??` operator; `requireNonNullElse` is a method call with explicit type and exception rules.

## 4. The Default Argument Is Evaluated Before Calling the Method

Java evaluates argument expressions before beginning method execution. Therefore, the expression passed in the `defaultObj` position is always evaluated, even when `obj` is non-null and the fallback value is not returned.

Example:

```java
String result = Objects.requireNonNullElse(
        "ready", loadDefaultValue());
```

`loadDefaultValue()` is still called before `requireNonNullElse` runs. This can cause unnecessary work if creating the fallback value is expensive, reads data, or has side effects.

If you need to create the fallback value lazily, use `Objects.requireNonNullElseGet`:

```java
String result = Objects.requireNonNullElseGet(
        "ready", () -> loadDefaultValue());
```

The Supplier is only called when the first value is null. When the first value is already present, the lambda body does not run.

## 5. Comparing requireNonNullElse and requireNonNullElseGet

Both methods were added in Java 9 and both aim for a non-null result:

| Criterion | `requireNonNullElse` | `requireNonNullElseGet` |
|---|---|---|
| Fallback argument | A value `T` | A `Supplier<? extends T>` |
| When fallback is created | Argument expression is evaluated before the call | Supplier is only called when the input is null |
| Suitable when | Fallback value is simple and already available | Fallback value is expensive to create or has side effects |
| If input is null and fallback is null | Throws `NullPointerException` | Throws `NullPointerException` if supplier is null or returns null |

Supplier example:

```java
String displayName = Objects.requireNonNullElseGet(
        configuredName,
        () -> loadNameFromProfile());
```

If `configuredName` is non-null, `loadNameFromProfile()` is not called. If `configuredName` is null, the supplier is called and its result must be non-null.

There is no need to use a supplier if the default value is a constant or is already computed. Using `requireNonNullElse` in that case keeps the code shorter and easier to read.

## 6. Program Testing Eager and Lazy Evaluation

The program below counts how many times the fallback-creating method is called. It shows that `requireNonNullElse` evaluates the default expression even when the input value is present, whereas `requireNonNullElseGet` only calls the supplier when needed.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

public class RequireNonNullElseDemo {
    private static String fallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "Guest";
    }

    public static void main(String[] args) {
        String configured = "Ada";
        System.out.println("configured = "
                + Objects.requireNonNullElse(configured, "Guest"));

        String missing = null;
        System.out.println("missing = "
                + Objects.requireNonNullElse(missing, "Guest"));

        System.out.println("non-null with null fallback = "
                + Objects.requireNonNullElse("Ada", null));

        AtomicInteger calls = new AtomicInteger();
        Objects.requireNonNullElse("ready", fallback(calls));
        System.out.println("eager fallback calls = " + calls.get());

        calls.set(0);
        Objects.requireNonNullElseGet("ready", () -> fallback(calls));
        System.out.println("lazy fallback calls = " + calls.get());

        try {
            Objects.requireNonNullElse(null, null);
        } catch (NullPointerException ex) {
            System.out.println(
                    "null primary and fallback = NullPointerException");
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -Xlint:all RequireNonNullElseDemo.java
java RequireNonNullElseDemo
```

Output:

```text
configured = Ada
missing = Guest
non-null with null fallback = Ada
eager fallback calls = 1
lazy fallback calls = 0
null primary and fallback = NullPointerException
```

The output `eager fallback calls = 1` occurs because `fallback(calls)` is an argument expression and is evaluated before the method is invoked. With the supplier, `get()` is not called when the primary value is already non-null, so the counter remains 0.

## 7. Comparison with Optional and the Conditional Operator

Fallback logic can be written using `Optional`:

```java
String displayName = Optional.ofNullable(configuredName)
        .orElse("Guest");
```

`Optional.orElse(defaultValue)` also evaluates the default expression before the call completes. If laziness is needed, use `orElseGet(supplier)`.

An important difference is that `Optional.orElse(null)` can return null when the Optional is empty. `Objects.requireNonNullElse` guarantees a non-null result when it returns normally; if the primary value is null, the fallback value must also be non-null.

For simple fallback values, the conditional operator is also a clear option:

```java
String displayName = configuredName != null
        ? configuredName
        : "Guest";
```

The conditional operator only evaluates the selected branch, so the default expression in the second branch only runs when the primary value is null. Choose the style that matches your intent: `requireNonNullElse` clearly expresses a non-null result contract; the conditional operator is suitable when custom selection logic is needed.

## 8. Common Mistakes

- Passing `null` for both arguments without handling `NullPointerException`.
- Assuming the default expression only runs when the input is null; that is not true for `requireNonNullElse`.
- Using `requireNonNullElse` when the fallback value is expensive to create or has side effects, causing unnecessary work.
- Using `requireNonNullElseGet` where the supplier returns null when the primary value is null.
- Using this method as a substitute for complex data validation; it only selects one of two values according to null rules.
- Confusing it with `Objects.requireNonNull`, which throws an exception immediately when the checked argument is null and does not accept a fallback value.

## 9. Usage Checklist

1. Can the input value be null?
2. Is the fallback value guaranteed to be non-null when the input is null?
3. Is computing the fallback value expensive or does it cause side effects?
4. If lazy evaluation is needed, have you used `requireNonNullElseGet` with an appropriate supplier?
5. Do you need to handle `NullPointerException` when both values are null?
6. Does the API contract truly require a non-null result, or should null be preserved as a valid state?

`Objects.requireNonNullElse` is a Java 9 utility for selecting a fallback value and ensuring a non-null result. Use it when the default value is already available; if creating the default needs to be deferred, use `requireNonNullElseGet`.