# Providing an Alternative `Optional` with `or` and `Supplier`

Since Java 9, `Optional<T>` provides the `or(Supplier<? extends Optional<? extends T>> supplier)` method. This method allows supplying an alternative `Optional` when the current `Optional` is empty. Because the supplier is only invoked when a fallback is needed, you can chain multiple lookup sources without manually checking `isPresent()` at each step.

The main idea: each lookup source returns an `Optional<T>`. You call `.or(...)` to move to the next source when the previous one has no value. At the end of the chain, the result is still an `Optional<T>` so the program can decide how to handle it.

## 1. What Is `Supplier`?

`Supplier<T>` is a functional interface in `java.util.function`. It represents an operation that takes no arguments and provides a value of type `T` when `get()` is called.

```java
@FunctionalInterface
public interface Supplier<T> {
    T get();
}
```

In practice, you usually pass a lambda or a method reference:

```java
Supplier<String> messageSupplier = () -> "Fallback value";
Supplier<Optional<String>> optionalSupplier = () -> Optional.of("Fallback value");
```

The two suppliers above have different return types. The first supplier returns `String`; the second supplier returns `Optional<String>`. This difference determines whether to use `orElseGet(...)` or `or(...)`.

## 2. Syntax and Semantics of `Optional.or`

```java
Optional<T> alternative = optional.or(supplier);
```

The generic signature in Java is:

```java
public Optional<T> or(
    Supplier<? extends Optional<? extends T>> supplier
);
```

Execution rules:

1. If `optional` holds a value, `or` returns the current `Optional` itself; the supplier is not called.
2. If `optional` is empty, `or` calls `supplier.get()` and returns the `Optional` provided by the supplier.
3. The supplier must return a non-null `Optional`. If `get()` returns `null`, the method throws `NullPointerException`.
4. The passed supplier object itself must also be non-null; passing a `null` supplier throws `NullPointerException`.
5. If the supplier throws an exception, that exception propagates to the caller.

`or` does not unwrap the value inside the `Optional`. Its result remains an `Optional<T>`, so you can continue calling `or(...)`, `map(...)`, `flatMap(...)`, `orElse(...)`, or other appropriate `Optional` methods.

## 3. Basic Example

```java
Optional<String> username = Optional.empty();

Optional<String> result = username.or(
    () -> Optional.of("guest")
);

System.out.println(result.orElse("unknown"));
```

Output:

```text
guest
```

`username` is empty, so the lambda executes. The lambda returns `Optional.of("guest")`, so `result` contains the value `guest`.

If the initial `Optional` already has a value:

```java
Optional<String> username = Optional.of("alice");

Optional<String> result = username.or(
    () -> Optional.of("guest")
);

System.out.println(result.orElse("unknown"));
```

Output:

```text
alice
```

The supplier is not called because `username` already has a value. This is the lazy fallback characteristic of `or`.

## 4. Chaining Multiple Lookup Sources with `or`

An application may look up data from multiple sources in priority order: cache, primary database, and then a backup source. Each lookup function returns an `Optional<T>`; if not found, the function returns `Optional.empty()`.

```java
Optional<User> user = findInCache(id)
    .or(() -> findInDatabase(id))
    .or(() -> findInBackup(id));
```

This style clearly expresses the priority order:

1. Use the result from the cache if available.
2. If the cache is empty, query the database.
3. If the database is also empty, query the backup source.
4. If all three are empty, the final result is `Optional.empty()`.

The supplier for each step is only invoked when all previous steps have failed to provide a value. As a result, expensive sources are not accessed when a result has already been found in a higher-priority source.

### Why Must the Supplier Return an `Optional`?

`or` is designed to replace an empty `Optional` with another `Optional`. Therefore, the supplier must have an `Optional` return type. If the fallback function only returns a `User`, use `orElseGet(...)` to obtain a replacement `User` after the `Optional` is empty.

Example:

```java
Optional<User> user = findUser(id)
    .or(() -> findUserInArchive(id));
```

In this example, both `findUser` and `findUserInArchive` return `Optional<User>`. There is no need to wrap with `Optional.of(...)` manually if the lookup function already returns an `Optional`.

## 5. Distinguishing `or`, `orElse`, and `orElseGet`

All three methods can handle an empty `Optional`, but their return types and how they provide the fallback differ.

| Method | Supplier/Argument | Return type | When is the fallback evaluated? |
| --- | --- | --- | --- |
| `or(...)` | `Supplier<? extends Optional<? extends T>>` | `Optional<T>` | Calls `get()` only when the current `Optional` is empty |
| `orElse(value)` | A value of type `T` | `T` | The argument expression is evaluated before the method call |
| `orElseGet(supplier)` | `Supplier<? extends T>` | `T` | Calls `get()` only when the current `Optional` is empty |

### `or`

Use when the alternative source also returns an `Optional` and you want to continue processing the `Optional` chain:

```java
Optional<String> value = findPrimary()
    .or(() -> findSecondary())
    .or(() -> findDefault());
```

### `orElse`

Use when a default value is already available:

```java
String value = findPrimary().orElse("default");
```

The argument to `orElse` is evaluated before the `orElse` call happens. If the expression that produces the default value is expensive or has side effects, that work still runs even when the `Optional` has a value.

### `orElseGet`

Use when the supplier directly returns the value to retrieve, rather than an `Optional`:

```java
String value = findPrimary().orElseGet(() -> loadDefaultValue());
```

`loadDefaultValue()` is only called when the `Optional` is empty. The supplier for `orElseGet` has return type `T`, whereas the supplier for `or` must return an `Optional`.

### Which Method Should You Choose?

- Need to fall back to another lookup function that returns an `Optional`: use `or`.
- Need an already available default value: use `orElse`.
- Need to produce a default value lazily: use `orElseGet`.
- Need to keep the result as an `Optional` for further `map`, `flatMap`, or `or` calls: use `or`.

## 6. Distinguishing `or` from `flatMap`

Both `or` and `flatMap` can accept a function returning an `Optional`, but they solve two different situations:

- `flatMap` runs when the `Optional` **has a value** and passes that value through a function that may return another `Optional`.
- `or` runs the supplier when the `Optional` is **empty** to supply an alternative `Optional`.

Example:

```java
Optional<Address> address = findUser(id)
    .flatMap(User::findAddress)
    .or(() -> findDefaultAddress());
```

Here `flatMap` finds the address from the user if the user is found. If there is no address, or no user, the resulting `Optional` is empty and `or` then invokes `findDefaultAddress()`.

Do not use `or` to transform an existing value; use `map` or `flatMap` for that purpose.

## 7. Complete Example Runnable on Java 9 or Later

The following program simulates three data sources in priority order. Each source returns an `Optional`, and `or` invokes the next source only when the previous one is empty. The final section also checks whether the supplier is invoked when the `Optional` already holds a value.

```java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public class Main {
    private static Optional<String> lookup(Map<String, String> source, String key) {
        return Optional.ofNullable(source.get(key));
    }

    private static Optional<String> resolve(
            String key,
            Map<String, String> primary,
            Map<String, String> secondary,
            Map<String, String> defaults) {
        return lookup(primary, key)
            .or(() -> lookup(secondary, key))
            .or(() -> lookup(defaults, key));
    }

    public static void main(String[] args) {
        Map<String, String> primary = Map.of("alpha", "primary");
        Map<String, String> secondary = Map.of("beta", "secondary");
        Map<String, String> defaults = Map.of("gamma", "default");

        System.out.println(resolve("alpha", primary, secondary, defaults).orElse("missing"));
        System.out.println(resolve("beta", primary, secondary, defaults).orElse("missing"));
        System.out.println(resolve("gamma", primary, secondary, defaults).orElse("missing"));
        System.out.println(resolve("delta", primary, secondary, defaults).orElse("missing"));

        AtomicInteger supplierCalls = new AtomicInteger();
        Optional<String> present = Optional.of("existing").or(() -> {
            supplierCalls.incrementAndGet();
            return Optional.of("fallback");
        });
        System.out.println(present.get());
        System.out.println(supplierCalls.get());
    }
}
```

Save as `Main.java`, compile, and run with JDK 9 or later:

```bash
javac --release 9 Main.java
java Main
```

Exact stdout:

```text
primary
secondary
default
missing
existing
0
```

Explanation:

1. `alpha` is found immediately in the primary source, so the result is `primary`.
2. `beta` is not in the primary source; the secondary source's supplier is called and returns `secondary`.
3. `gamma` is only in the default source, so both earlier suppliers are called before `default` is found.
4. `delta` is not in any of the three sources, so the `or` chain still returns an empty `Optional`; `orElse("missing")` supplies the display string.
5. The `present` `Optional` already contains `existing`; the fallback supplier is not called, so the counter remains `0`.

## 8. Null Rules, Exceptions, and Laziness

`Optional` is designed to represent the presence or absence of a value, so fallback methods must follow a clear contract:

- Do not pass a `null` supplier to `or`; the call will throw `NullPointerException`.
- The supplier is invoked when the current `Optional` is empty. The supplier must return a non-null `Optional`.
- If the supplier returns `Optional.empty()`, the result remains empty and a subsequent `or` call can continue trying another source.
- If the supplier returns `null` instead of an `Optional`, `or` throws `NullPointerException`.
- If the supplier throws an exception, the exception propagates outward; `or` does not automatically catch or convert exceptions into an empty `Optional`.
- Do not use the supplier to mutate the data source being processed or create hard-to-control side effects.

Example of a supplier returning empty and continuing the chain:

```java
Optional<String> result = Optional.<String>empty()
    .or(Optional::empty)
    .or(() -> Optional.of("last resort"));
```

The final result contains `last resort` because the first supplier returned an empty `Optional`, so the next `or` step was executed.

## 9. Common Mistakes

1. **Supplier returns a plain value instead of an `Optional`.** `or` requires the supplier to return an `Optional`; if you only need to return a `String`, use `orElseGet`.
2. **Confusing `or` with `orElse`.** `or` returns an `Optional`, whereas `orElse` retrieves the inner value or a replacement value.
3. **Confusing the `Supplier` type.** `or` accepts a `Supplier<Optional<T>>` in general; `orElseGet` accepts a supplier returning `T`.
4. **Calling `Optional.of(supplier.get())` when the supplier may return `null`.** `Optional.of(null)` throws `NullPointerException`; if converting a possibly null value to an `Optional`, use `Optional.ofNullable(...)`.
5. **Supplier returning `null`.** With `or`, the supplier's result must be a non-null `Optional`; use `Optional.empty()` when nothing is found.
6. **Assuming the supplier is always called.** The supplier executes only when the current `Optional` is empty; if the `Optional` has a value, the fallback does not run.
7. **Using `or` to transform an existing value.** Use `map` or `flatMap` for transformations; `or` only provides an alternative when empty.
8. **Putting expensive work in the `orElse` argument.** The argument is evaluated before the call; use `orElseGet` if you need to defer creating a plain value, or `or` if you need to defer an alternative `Optional`.
9. **Catching exceptions in every supplier and returning `Optional.empty` without considering business rules.** Only convert errors into an absent result when that is genuinely a business rule; system errors or programming bugs should be handled separately.

## 10. Key Takeaways

1. `Optional.or(...)` was added in Java 9.
2. `or` accepts a `Supplier` returning an `Optional` and returns an `Optional`.
3. The supplier is called only when the current `Optional` is empty; the passed supplier must be non-null.
4. The supplier must return a non-null `Optional`; it may return `Optional.empty()` to allow trying the next source.
5. Chaining multiple `or` calls builds a prioritized fallback chain without repeating `isPresent()`.
6. `orElse` returns a value and accepts an eagerly evaluated argument; `orElseGet` returns a value from a lazily invoked `Supplier`; `or` returns an alternative `Optional`.
7. Use `flatMap` to transform a present value into an `Optional`; use `or` to find an alternative when no value is present.
