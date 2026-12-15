# Null Rules for Default Values and Suppliers

## 1. The Fallback Value Selection Problem

In Java, a reference can hold the value `null`. When a program needs a fallback value, two things must be clearly determined: whether the input value takes precedence, and whether the fallback value is required to be non-null.

Starting in Java 9, the `java.util.Objects` class provides two related methods:

- `Objects.requireNonNullElse(obj, defaultObj)`: takes an already-available default value.
- `Objects.requireNonNullElseGet(obj, supplier)`: takes a `Supplier` to create the default value when needed.

Both return a non-null value if they complete normally. If the input value is null and the fallback also fails to provide a non-null value, the method throws `NullPointerException`.

## 2. Rules of requireNonNullElse

Method signature:

```java
public static <T> T requireNonNullElse(T obj, T defaultObj)
```

Rules:

1. If `obj` is non-null, return `obj` itself.
2. If `obj` is null and `defaultObj` is non-null, return `defaultObj`.
3. If both are null, throw `NullPointerException`.

The default value can be a constant, a precomputed variable, or the result of a method call.

```java
String configuredName = "Ada";
String displayName =
        Objects.requireNonNullElse(configuredName, "Guest");

String missingName = null;
String fallbackName =
        Objects.requireNonNullElse(missingName, "Guest");
```

The results are `"Ada"` and `"Guest"`, respectively. In the first case, the default value is not chosen. In the second case, it is returned because the primary value is null.

An important point: Java evaluates all argument expressions before invoking a method. Therefore, if you write:

```java
String name = Objects.requireNonNullElse(
        configuredName, loadDefaultName());
```

then `loadDefaultName()` still runs even when `configuredName` is non-null. This is eager evaluation. If creating the default consumes resources or has side effects, the program may perform unnecessary work.

## 3. Rules of requireNonNullElseGet

Method signature:

```java
public static <T> T requireNonNullElseGet(
        T obj, Supplier<? extends T> supplier)
```

`Supplier` is a functional interface in `java.util.function`. Its `get()` method takes no arguments and returns a value. A parameterless lambda such as `() -> loadDefaultName()` can be used as a Supplier.

Rules:

1. If `obj` is non-null, return `obj` and do not call the supplier.
2. If `obj` is null, call `supplier.get()` and return the result if the result is non-null.
3. If `obj` is null and the supplier is null, or the supplier returns null, throw `NullPointerException`.

Example:

```java
String displayName = Objects.requireNonNullElseGet(
        configuredName,
        () -> loadDefaultName());
```

If `configuredName` has a value, the lambda is not executed. If `configuredName` is null, the lambda runs to produce the fallback value. This is lazy evaluation (evaluating only when needed).

A supplier does not by itself guarantee a non-null result. The contract of `requireNonNullElseGet` itself requires the supplier's result to be non-null when the supplier is called. If the supplier throws an unchecked exception, that exception propagates to the caller.

## 4. Comparing the Two Ways of Providing a Default Value

| Criterion | `requireNonNullElse` | `requireNonNullElseGet` |
|---|---|---|
| Second argument | Value `T` | `Supplier<? extends T>` |
| Evaluation behavior | Default expression is evaluated before the call | Supplier only runs when `obj` is null |
| When `obj` is non-null | Returns `obj`; default value has already been computed | Returns `obj`; supplier is not called |
| When `obj` is null | Uses `defaultObj` | Calls `supplier.get()` |
| Null fallback value | Throws `NullPointerException` if both values are null | Throws `NullPointerException` if supplier is null or returns null when needed |
| Suitable case | Simple, cheap, and already-available default | Default needs computation, data access, or should only be created when needed |

Use `requireNonNullElse` when the fallback value is already available and incurs no significant cost. Use `requireNonNullElseGet` when you want to defer value creation, avoid I/O, or avoid unnecessary side effects.

Do not create a Supplier just to wrap a simple constant. A lambda does not make code better if there is no benefit in lazy evaluation or logic organization.

## 5. Runnable Example: Eager, Lazy, and Null Cases

The following program tests input values, default evaluation behavior, and cases where a valid fallback value cannot be produced.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

public class RequireDefaultSupplierDemo {
    private static String loadFallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "Guest";
    }

    public static void main(String[] args) {
        String present = Objects.requireNonNullElse("Ada", "Guest");
        String missing = Objects.requireNonNullElse(null, "Guest");
        System.out.println("present = " + present);
        System.out.println("missing = " + missing);

        AtomicInteger eagerCalls = new AtomicInteger();
        String eager = Objects.requireNonNullElse(
                "ready", loadFallback(eagerCalls));
        System.out.println("eager result = " + eager);
        System.out.println("eager fallback calls = " + eagerCalls.get());

        AtomicInteger lazyCalls = new AtomicInteger();
        String lazy = Objects.requireNonNullElseGet(
                "ready", () -> loadFallback(lazyCalls));
        System.out.println("lazy result = " + lazy);
        System.out.println("lazy fallback calls = " + lazyCalls.get());

        String generated = Objects.requireNonNullElseGet(
                null, () -> loadFallback(lazyCalls));
        System.out.println("generated fallback = " + generated);
        System.out.println("lazy fallback calls after null = "
                + lazyCalls.get());

        try {
            Objects.requireNonNullElse(null, null);
        } catch (NullPointerException ex) {
            System.out.println("both values null = NullPointerException");
        }

        try {
            Objects.requireNonNullElseGet(null, () -> null);
        } catch (NullPointerException ex) {
            System.out.println(
                    "supplier returned null = NullPointerException");
        }
    }
}
```

Save the source code in `RequireDefaultSupplierDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all RequireDefaultSupplierDemo.java
java RequireDefaultSupplierDemo
```

Output:

```text
present = Ada
missing = Guest
eager result = ready
eager fallback calls = 1
lazy result = ready
lazy fallback calls = 0
generated fallback = Guest
lazy fallback calls after null = 1
both values null = NullPointerException
supplier returned null = NullPointerException
```

The counters show that `loadFallback` is called once when passed directly to `requireNonNullElse`, even though the primary value is already `"ready"`. With `requireNonNullElseGet`, the supplier is not called when the primary value is non-null; it is only called when the input is null.

## 6. When and How Many Times Is the Supplier Called?

`requireNonNullElseGet` does not cache the supplier's result. Each time the method is called with a null first argument, the supplier is invoked during that call.

Example:

```java
Supplier<String> supplier = this::loadFromDatabase;

String first = Objects.requireNonNullElseGet(null, supplier);
String second = Objects.requireNonNullElseGet(null, supplier);
```

If both calls take the fallback branch, `loadFromDatabase` runs twice. If you need to reuse a computed value, store the result in a variable or a cache with a clearly designed lifecycle.

A supplier can also contain I/O or logic with side effects. Only place such operations in a supplier when they truly need to be deferred and when invoking them repeatedly is safe by design.

## 7. Comparison with Optional and requireNonNull

`Optional` can be used to represent a value that may be absent:

```java
String name = Optional.ofNullable(configuredName)
        .orElse("Guest");
```

`Optional.orElse(defaultValue)` also evaluates the default expression before the call. If lazy evaluation is needed, use `orElseGet(supplier)`.

However, `Optional.orElse` can return null if the Optional is empty and the default value is null. `Optional.orElseGet` can also return null if the supplier returns null. In contrast, `Objects.requireNonNullElse` and `requireNonNullElseGet` require the fallback result to be non-null when that value is needed.

If null is invalid data and there is no appropriate default value, use `Objects.requireNonNull(value)` to throw an exception at the check point. That method checks a mandatory non-null precondition rather than producing a fallback value.

## 8. Common Mistakes and How to Avoid Them

- **Passing two null values:** `requireNonNullElse(null, null)` cannot choose a valid value and throws `NullPointerException`.
- **Supplier returning null:** when the input value is null, the supplier must return a non-null value.
- **Confusing eager with lazy:** passing `loadDefault()` directly into `requireNonNullElse` does not defer the call; a lambda or method reference with `requireNonNullElseGet` is required.
- **Creating an unnecessary Supplier:** if the default value is a constant or already available, use the method that accepts a direct value.
- **Assuming the Supplier is cached:** the supplier can be called again each time a fallback is needed; the API does not memoize results.
- **Masking configuration errors:** if the fallback is also invalid, do not use a dummy value to hide the error. Let the exception propagate or validate the data according to the application's contract.

## 9. API Selection Checklist

1. Can the primary value be null?
2. If the primary value is null, is there a fallback guaranteed to be non-null?
3. Is the fallback already available or does it have to be computed?
4. Is creating the fallback expensive or does it have side effects?
5. If the fallback needs to be lazy, does the supplier return a non-null value?
6. Is the supplier safe when called multiple times?
7. If there is no valid fallback, should the application throw an exception immediately at the check point?

`Objects.requireNonNullElse` and `Objects.requireNonNullElseGet` are both Java 9 APIs for selecting a non-null fallback value. The core difference lies in how the fallback is provided: one accepts an already-evaluated value, while the other accepts a Supplier to create the value only when the input is actually null.