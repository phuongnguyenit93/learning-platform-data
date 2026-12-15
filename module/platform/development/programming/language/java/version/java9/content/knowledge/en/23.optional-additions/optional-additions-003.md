# Supplier Invocation Timing and Null Return Constraints in Optional

Methods that accept a `Supplier` allow deferring the computation of a fallback value or alternative result until it is actually needed. However, each API has its own contract regarding when `get()` is called, what values are allowed to be returned, and how `null` is handled.

Points to distinguish in modern Java:

- `Optional.orElseGet()` calls the `Supplier` only when the `Optional` is empty; the `Supplier` may return `null`, though doing so is generally discouraged.
- `Optional.or()` (Java 9) retrieves an alternative `Optional` only when the current `Optional` is empty; the `Supplier` must return a non-null `Optional`.
- `Optional.orElseThrow()` calls the `Supplier` only when the `Optional` is empty; the `Supplier` must produce a non-null exception.
- `Objects.requireNonNullElseGet()` (Java 9) calls the `Supplier` only when the input value is `null`; the `Supplier` result must also be non-null.

These rules directly affect side effects, performance, exceptions, and the correctness of calling code.

## 1. What Is a Supplier and What Gets Deferred?

`Supplier<T>` is a functional interface with the method `T get()`. It describes an operation that supplies a value when called, without necessarily computing the value when the lambda or method reference is created.

Example:

```java
Supplier<String> supplier = () -> {
    System.out.println("Computing fallback");
    return "fallback";
};
```

When creating the `supplier` variable, the lambda body does not run yet. The line `Computing fallback` is printed only when `supplier.get()` is called.

Two points in time must be distinguished:

1. **Creating or passing the Supplier:** the expression that creates the `Supplier` object is evaluated when the method call occurs.
2. **Invoking the Supplier:** the body of the lambda or method reference runs only when the API calls `get()`.

Therefore, `orElseGet(() -> expensiveCall())` defers `expensiveCall()`; whereas `orElse(expensiveCall())` executes `expensiveCall()` before calling `orElse`.

## 2. `orElse()` and `orElseGet()`: Eager vs. Lazy

### 2.1. `orElse(value)` Evaluates Its Argument Immediately

`Optional.orElse(T other)` returns the held value if the `Optional` is present; otherwise, it returns `other`. Java must evaluate argument expressions before calling a method, so the expression producing the fallback value still runs even when the `Optional` already holds a value.

```java
String result = Optional.of("primary")
        .orElse(loadFallback());
```

In this example, `loadFallback()` has already been called before `orElse()` decides to return `"primary"`. If creating the fallback value involves I/O, a database query, or side effects, that work still happens.

### 2.2. `orElseGet(supplier)` Calls Only When the Optional Is Empty

`Optional.orElseGet(Supplier<? extends T> supplier)` calls `supplier.get()` only when the `Optional` has no value:

```java
String result = Optional.of("primary")
        .orElseGet(() -> loadFallback());
```

In this case, `loadFallback()` does not run because the `Optional` already has a value. If the `Optional` is empty, the `Supplier` is called at the exact moment the fallback is needed.

| Situation | `orElse(value)` | `orElseGet(supplier)` |
|---|---|---|
| `Optional` has a value | Argument `value` is already computed; returns present value | Does not call `supplier.get()`; returns present value |
| `Optional` is empty | Returns the computed argument | Calls `Supplier` and returns its result |
| Creating fallback is expensive | Still incurs cost even when unused | Avoids cost if `Optional` has a value |
| `Supplier` throws exception | `Supplier` does not apply | Exception arises only if `Supplier` is called |

Use `orElse()` when the fallback value is simple, cheap, and safe to compute upfront. Use `orElseGet()` when the fallback needs to be computed conditionally or may be expensive.

## 3. Null Constraints of `orElseGet()`

`orElseGet()` does not require the `Supplier` result to be non-null. If the `Optional` is empty and the `Supplier` returns `null`, the method returns `null`:

```java
String result = Optional.<String>empty().orElseGet(() -> null);
System.out.println(result == null); // true
```

This does not make the `Optional` contain `null`; the `Optional` remains empty. It is the return value of the `orElseGet()` call itself that is `null`. Therefore, if the result is assigned to a variable or passed onward as a regular value, the caller must handle the possibility of `null`.

The contract regarding a `null` `Supplier` also depends on whether the `Supplier` needs to be called:

- `Optional` has a value and `Supplier` is `null`: the method returns the present value without dereferencing the `Supplier`, so it does not throw `NullPointerException`.
- `Optional` is empty and `Supplier` is `null`: the method needs to call `get()`, so it throws `NullPointerException`.
- `Optional` is empty and `Supplier` returns `null`: the method returns `null`.

You should not intentionally return `null` from a `Supplier` if the program's goal is to maintain a non-null data rule. Return a valid fallback value or use an API whose contract requires a non-null result.

## 4. `Optional.or()`: Supplier Must Return a Non-Null Optional

Java 9 added `Optional.or(Supplier<? extends Optional<? extends T>> supplier)`. This method is useful when the fallback source may also fail to find data, such as checking a cache first and only then querying a repository.

```java
Optional<User> user = findInCache(userId)
        .or(() -> findInDatabase(userId));
```

If the initial `Optional` has a value, the `Supplier` is not called and the initial `Optional` itself is returned. If the initial `Optional` is empty, the `Supplier` is called and must return a non-null `Optional`. The `Supplier` may return `Optional.empty()` if the fallback source also has no result.

Example:

```java
Optional<String> result = Optional.<String>empty()
        .or(() -> Optional.of("secondary"));
```

Unlike `orElseGet()`, `or()` does not allow the `Supplier` to return `null`. If the `Supplier` returns `null`, `or()` throws `NullPointerException` because the method's result must always be a valid `Optional`.

An important detail: `or()` checks that the `Supplier` itself is non-null as soon as the method is called, even when the initial `Optional` already holds a value. Therefore:

```java
Optional.of("present").or(null); // NullPointerException
```

This differs from `orElseGet(null)`, which does not dereference the `Supplier` if the `Optional` currently holds a value.

## 5. `orElseThrow(Supplier)`: Supplier Must Create an Exception

`Optional.orElseThrow(Supplier<? extends X> exceptionSupplier)` returns the value if the `Optional` is present. If the `Optional` is empty, it calls the `Supplier` and throws the exception created by the `Supplier`.

```java
User user = findUser(userId)
        .orElseThrow(() -> new UserNotFoundException(userId));
```

The `Supplier` does not run when the `Optional` has a value. When the `Optional` is empty, the `Supplier` must return a non-null exception. If the `Supplier` returns `null`, throwing the exception cannot proceed and Java throws `NullPointerException`.

A `null` `Supplier` is likewise only dereferenced in the empty `Optional` branch:

- `Optional` has a value: `orElseThrow(null)` still returns the present value.
- `Optional` is empty: `orElseThrow(null)` throws `NullPointerException` when attempting to call the `Supplier`.

Choose an exception that accurately reflects the contract of the class or application layer. Avoid using a generic exception when you can clearly express the cause, such as a missing record or invalid data.

## 6. Comparison with `Objects.requireNonNullElseGet()`

Java 9 added `Objects.requireNonNullElseGet(T obj, Supplier<? extends T> supplier)` to choose a default value for a possibly null reference.

```java
String displayName = Objects.requireNonNullElseGet(
        configuredName,
        () -> loadDefaultName()
);
```

If `configuredName` is non-null, the method returns that value immediately without calling the `Supplier`. If `configuredName` is `null`, the `Supplier` is called to produce a fallback value.

Unlike `Optional.orElseGet()`, this method requires both the used `Supplier` and the value returned by the `Supplier` to be non-null:

- `obj` is non-null: the `Supplier` is not called; a `null` `Supplier` does not cause an error in this branch.
- `obj` is `null` and `Supplier` is `null`: throws `NullPointerException`.
- `obj` is `null` and `Supplier` returns `null`: throws `NullPointerException`.

If you want to accept a `null` result, `requireNonNullElseGet()` is not suitable. Choose an API whose contract matches the data or validate the value before continuing.

## 7. Comparison Table of Call Timing and Null Rules

| API | When is the Supplier called? | Null Supplier | Supplier returns null |
|---|---|---|---|
| `Optional.orElseGet()` | Only when `Optional` is empty | Fails only if it needs to be called | Allowed; method result is `null` |
| `Optional.or()` | Only when `Optional` is empty | Rejected even when `Optional` has a value | Rejected; must return non-null `Optional` |
| `Optional.orElseThrow(Supplier)` | Only when `Optional` is empty | Fails when it needs to be called | Causes `NullPointerException` instead of throwing expected exception |
| `Objects.requireNonNullElseGet()` | Only when the input argument is `null` | Fails if it needs to be called | Rejected; result must be non-null |

This table distinguishes **whether the `Supplier` itself is `null`** from **whether the result produced by the `Supplier` is `null`**. These are two different cases and can occur at different times.

## 8. Complete Example Verifying Call Timing and Null Behavior

The following `SupplierTimingDemo.java` file runs on Java 9 or later. The example uses a counter to demonstrate whether the `Supplier` is invoked and tests the key `null` cases.

```java
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class SupplierTimingDemo {
    private static String fallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return "fallback";
    }

    private static Optional<String> optionalFallback(AtomicInteger calls) {
        calls.incrementAndGet();
        return Optional.of("secondary");
    }

    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        String eager = Optional.of("primary").orElse(fallback(calls));
        System.out.println("orElse eager value: " + eager);
        System.out.println("orElse eager calls: " + calls.get());

        calls.set(0);
        String lazy = Optional.of("primary").orElseGet(() -> fallback(calls));
        System.out.println("orElseGet value: " + lazy);
        System.out.println("orElseGet calls: " + calls.get());

        String missing = Optional.<String>empty().orElseGet(() -> fallback(calls));
        System.out.println("orElseGet fallback: " + missing);
        System.out.println("orElseGet calls after empty: " + calls.get());

        calls.set(0);
        Optional<String> chained = Optional.<String>empty()
                .or(() -> optionalFallback(calls));
        System.out.println("or fallback: " + chained.orElse("none"));
        System.out.println("or supplier calls: " + calls.get());

        Optional<String> emptyFallback = Optional.<String>empty().or(Optional::empty);
        System.out.println("or empty fallback present: " + emptyFallback.isPresent());

        try {
            Optional.of("present").or(null);
        } catch (NullPointerException ex) {
            System.out.println("or null Supplier with present Optional: NullPointerException");
        }

        try {
            Optional.<String>empty().or(() -> null);
        } catch (NullPointerException ex) {
            System.out.println("or Supplier returning null: NullPointerException");
        }

        try {
            Optional.<String>empty().orElseThrow(() -> new IllegalStateException("missing"));
        } catch (IllegalStateException ex) {
            System.out.println("orElseThrow message: " + ex.getMessage());
        }

        try {
            Optional.<String>empty().orElseThrow(() -> null);
        } catch (NullPointerException ex) {
            System.out.println("orElseThrow Supplier returning null: NullPointerException");
        }

        String safeNullSupplier = Optional.of("present").orElseGet(null);
        System.out.println("orElseGet null Supplier with present Optional: " + safeNullSupplier);

        try {
            Optional.<String>empty().orElseGet(null);
        } catch (NullPointerException ex) {
            System.out.println("orElseGet null Supplier with empty Optional: NullPointerException");
        }

        String nullableFallback = Optional.<String>empty().orElseGet(() -> null);
        System.out.println("orElseGet Supplier returning null: " + nullableFallback);

        String safeObjectsFallback = Objects.requireNonNullElseGet("present", null);
        System.out.println("requireNonNullElseGet null Supplier with value: " + safeObjectsFallback);

        try {
            Objects.requireNonNullElseGet(null, () -> null);
        } catch (NullPointerException ex) {
            System.out.println("requireNonNullElseGet Supplier returning null: NullPointerException");
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all SupplierTimingDemo.java
java SupplierTimingDemo
```

Stdout:

```text
orElse eager value: primary
orElse eager calls: 1
orElseGet value: primary
orElseGet calls: 0
orElseGet fallback: fallback
orElseGet calls after empty: 1
or fallback: secondary
or supplier calls: 1
or empty fallback present: false
or null Supplier with present Optional: NullPointerException
or Supplier returning null: NullPointerException
orElseThrow message: missing
orElseThrow Supplier returning null: NullPointerException
orElseGet null Supplier with present Optional: present
orElseGet null Supplier with empty Optional: NullPointerException
orElseGet Supplier returning null: null
requireNonNullElseGet null Supplier with value: present
requireNonNullElseGet Supplier returning null: NullPointerException
```

The first lines show that `orElse()` computes the fallback immediately, whereas `orElseGet()` does not call the `Supplier` when the `Optional` holds a value. The later lines demonstrate that `or()` checks for a `null` `Supplier` even in the present branch, while also requiring the `Supplier` result to be a valid `Optional`. `orElseThrow()` requires a non-null exception when the `Optional` is empty. `requireNonNullElseGet()` calls the `Supplier` only when the input reference is `null` and requires a non-null default value.

## 9. Common Mistakes

1. **Using `orElse(expensiveCall())` thinking the call only runs when `Optional` is empty:** the argument is evaluated before entering the method. Use `orElseGet(() -> expensiveCall())` if deferral is needed.
2. **Assuming all `Supplier` methods share the same null contract:** `orElseGet` allows returning `null`; `or`, `orElseThrow`, and `requireNonNullElseGet` have different requirements.
3. **Assuming a `null` `Supplier` always fails immediately:** when the error occurs depends on the API. `or()` checks the `Supplier` immediately; `orElseGet()` only dereferences it in the empty branch.
4. **Returning `null` from the `Supplier` of `or()`:** the method requires a non-null `Optional`. Use `Optional.empty()` if the fallback source has no data.
5. **Returning `null` from the exception `Supplier`:** `orElseThrow` requires an exception to throw. Create an appropriate exception.
6. **Using `orElseGet` while forgetting the result can be `null`:** if business logic requires the value to always be non-null, validate it or choose an API with a non-null contract.
7. **Placing side effects in a `Supplier` without understanding how often it runs:** the `Supplier` runs only in the required branch, but if the API call is inside a loop, it can still be invoked many times across executions.
8. **Confusing lambda creation with `Supplier` invocation:** the lambda body does not run on creation; it runs only when the API calls `get()`.

## 10. How to Choose the Right API

- Need a simple default value that can be computed immediately: use `orElse(value)`.
- Need to compute a fallback value conditionally: use `orElseGet(supplier)`.
- Need to fall back to another lookup source that may still find nothing: use `or(supplier)` and always return a non-null `Optional`.
- Need to stop execution with an exception when no value is present: use `orElseThrow(exceptionSupplier)`.
- Need to replace a `null` reference with a non-null value: use `Objects.requireNonNullElseGet(value, supplier)`.

Design `Supplier` instances without unnecessary side effects, be clear about whether the API can return `null`, and rely only on the `Supplier` being invoked in the branch specified by the contract. This avoids unintended expensive work, hard-to-trace null errors, and inconsistent behavior across APIs.
