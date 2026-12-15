# Distinguishing `Optional.or` from Direct Default Values in Java

Java 9 added `Optional.or(Supplier)` to provide an alternative `Optional` when the current `Optional` is empty. This method differs from `orElse(value)` and `orElseGet(supplier)`: `or` keeps the result wrapped in an `Optional`, whereas the two `orElse` methods return the inner value directly.

The three styles serve different purposes:

- `orElse(defaultValue)`: returns the present value or a directly passed default value.
- `orElseGet(supplier)`: returns the present value or invokes a `Supplier` to create a default value when needed.
- `or(supplierOfOptional)`: returns the present `Optional` or invokes a `Supplier` to look up an alternative `Optional`.

The key aspects to pay attention to are when the default expression is evaluated, the return type, and how the case of not finding a result is represented.

## 1. `Optional` Represents a Potentially Absent Value

`Optional<T>` is an object holding at most one non-null value. An `Optional` can be in one of two states:

~~~java
Optional<String> present = Optional.of("Java");
Optional<String> empty = Optional.empty();
~~~

- `Optional.of(value)` creates a present `Optional` and throws `NullPointerException` if `value` is `null`.
- `Optional.ofNullable(value)` creates an empty `Optional` when `value` is `null`.
- `Optional.empty()` represents the state of having no value.

`Optional` helps APIs express the possibility of not finding data explicitly, rather than using `null` as an implicit result. When processing an `Optional`, you must decide whether to preserve the absent state for further handling or turn it into a default value.

## 2. `orElse(value)`: Using a Direct Default Value

Signature:

~~~java
T orElse(T other)
~~~

If the `Optional` has a value, `orElse` returns that value. If the `Optional` is empty, the method returns the `other` argument.

~~~java
String name = Optional.of("An").orElse("Unknown");
String missing = Optional.<String>empty().orElse("Unknown");
~~~

Result:

- `name` is `"An"`.
- `missing` is `"Unknown"`.

### Arguments Are Evaluated Before the Method Call

Java evaluates method call arguments before performing the call itself. Therefore, the expression passed to `orElse` is always evaluated, even when the `Optional` already holds a value.

~~~java
private static String createDefault() {
    System.out.println("Creating default value");
    return "Default";
}

String result = Optional.of("Data already present")
    .orElse(createDefault());
~~~

This snippet still prints `Creating default value`, even though the final result is `Data already present`. If the default expression is expensive, queries a database, reads a file, or has side effects, this unnecessary evaluation can cause wasted work or alter program behavior.

Using `orElse` is appropriate when the default value is a constant, cheap to create, or already computed and evaluating it unconditionally causes no issues.

## 3. `orElseGet(supplier)`: Creating a Default Value When Needed

Signature:

~~~java
T orElseGet(Supplier<? extends T> supplier)
~~~

Unlike `orElse`, `orElseGet` accepts a `Supplier`. The `Supplier` is called only when the `Optional` is empty.

~~~java
String name = Optional.of("An")
    .orElseGet(() -> createDefault());

String missing = Optional.<String>empty()
    .orElseGet(() -> createDefault());
~~~

- For a present `Optional`, the `Supplier` is not called.
- For an empty `Optional`, the `Supplier` is called and its return value is used as the result.

You can pass a method reference when the value-creating method requires no arguments:

~~~java
String name = optionalName.orElseGet(this::loadDefaultName);
~~~

### Choosing `orElse` or `orElseGet`?

| Criterion | `orElse(value)` | `orElseGet(supplier)` |
|---|---|---|
| Argument | Value `T` | `Supplier` producing `T` |
| When default value is created | Before the method call | Only when `Optional` is empty |
| When `Optional` already has a value | Argument expression is still evaluated | `Supplier` is not called |
| Suitable for | Constants or already available values | Values requiring computation, queries, or costly creation |

Do not assume `orElseGet` is always better by default. For a simple constant like `"UNKNOWN"`, `orElse("UNKNOWN")` is often easier to read. For an operation with cost or side effects, `orElseGet` clearly communicates deferred evaluation.

If the `Supplier` throws an unchecked exception, the exception propagates when the `Supplier` is actually invoked. If the `Optional` has a value and the `Supplier` is not called, any exception inside the `Supplier` body does not occur.

## 4. `or(supplierOfOptional)`: Providing an Alternative `Optional`

API signature since Java 9:

~~~java
Optional<T> or(
    Supplier<? extends Optional<? extends T>> supplier
)
~~~

`or` accepts a `Supplier` returning an `Optional`. If the current `Optional` has a value, it is preserved. If the current `Optional` is empty, the `Supplier` is called and the `Optional` returned by the `Supplier` becomes the result.

~~~java
Optional<String> name = findFromCache()
    .or(() -> findFromDatabase());
~~~

If the cache finds the name, the database query is not executed. Only if the cache is empty is the database lookup method called.

The main difference is that the result still has type `Optional<T>`. If the alternative source also fails to find a value, it can return `Optional.empty()` and the absent state continues to be preserved.

### Chaining Multiple Lookup Sources

This is the classic use case for `or`:

~~~java
Optional<User> user = findInCache(userId)
    .or(() -> findInPrimaryDatabase(userId))
    .or(() -> findInArchive(userId));
~~~

Lookup order:

1. Check the cache.
2. Only if the cache is empty, check the primary database.
3. Only if the primary source is also empty, check the archive.
4. If all sources are empty, the final result remains `Optional.empty()`.

Fallback steps are evaluated lazily in order. Once a result is found at one step, subsequent `Supplier`s are not called.

### `Supplier` Must Return a Non-Null `Optional`

`or` requires the `Supplier` to be non-null and the result from `supplier.get()` to be non-null as well. If the `Supplier` returns `null`, the method throws `NullPointerException`. Wrap a possibly null result using `Optional.ofNullable`:

~~~java
Optional<String> fallback = optional.or(
    () -> Optional.ofNullable(loadNullableName())
);
~~~

If `loadNullableName()` returns `null`, the `Supplier` returns an empty `Optional`. Then the result of `or` remains an empty `Optional`.

Two cases must be distinguished:

- `Optional.empty()`: valid, representing that no alternative result was found.
- `null` in place of an `Optional`: invalid under the contract of `or` and causes `NullPointerException`.

Even when the current `Optional` has a value, the `Supplier` object passed to `or` must still be non-null. However, the `Supplier`'s `get()` method is called only when the current `Optional` is empty.

## 5. Comparing All Three Approaches in the Same Scenario

Suppose a program looks up a username in a cache. If the cache has no data, the program can generate a default name or continue searching in another source.

| Method | Fallback input | Return value | When to use |
|---|---|---|---|
| `orElse("Guest")` | A `String` value | `String` | Need the final value immediately |
| `orElseGet(this::createGuest)` | `Supplier` producing `String` | `String` | Need to create the final value lazily |
| `or(this::findFromDatabase)` | `Supplier` producing `Optional` | `Optional<String>` | Need to try another source while preserving present/absent state |

Example:

~~~java
Optional<String> cachedName = findFromCache();

String direct = cachedName.orElse("Guest");

String lazy = cachedName.orElseGet(this::createGuest);

Optional<String> searched = cachedName.or(this::findFromDatabase);
~~~

Both `direct` and `lazy` have type `String`. The `searched` variable still has type `Optional<String>`. If data is not found in either the cache or the database, `searched` can be empty so the calling layer decides how to proceed.

Do not use `orElse("Guest")` too early if downstream business layers still need to distinguish "user not found" from "user named Guest". Turning an `Optional` into a default value loses information about the origin of the result.

## 6. Runnable Java Example: `Supplier` Invocation Timing

The following program illustrates the difference between a direct default value, a `Supplier` producing a value, and a `Supplier` returning an `Optional`.

~~~java
import java.util.Optional;

public class OptionalOrFallbackExample {
    private static String createDirectDefault() {
        System.out.println("evaluate direct default");
        return "default";
    }

    private static String createLazyDefault() {
        System.out.println("evaluate lazy default");
        return "lazy";
    }

    private static Optional<String> findFirstFallback() {
        System.out.println("lookup first fallback");
        return Optional.empty();
    }

    private static Optional<String> findSecondFallback() {
        System.out.println("lookup second fallback");
        return Optional.of("secondary");
    }

    private static Optional<String> findUnusedFallback() {
        System.out.println("lookup unused fallback");
        return Optional.of("unused");
    }

    public static void main(String[] args) {
        Optional<String> present = Optional.of("cache");

        System.out.println("-- orElse: direct default --");
        String direct = present.orElse(createDirectDefault());
        System.out.println("result=" + direct);

        System.out.println("-- orElseGet: supplier default --");
        String lazy = present.orElseGet(
            OptionalOrFallbackExample::createLazyDefault
        );
        System.out.println("result=" + lazy);

        System.out.println("-- orElseGet on empty --");
        String emptyFallback = Optional.<String>empty()
            .orElseGet(OptionalOrFallbackExample::createLazyDefault);
        System.out.println("result=" + emptyFallback);

        System.out.println("-- or: Optional fallback chain --");
        Optional<String> searched = Optional.<String>empty()
            .or(OptionalOrFallbackExample::findFirstFallback)
            .or(OptionalOrFallbackExample::findSecondFallback);
        System.out.println("result=" + searched.orElse("none"));

        System.out.println("-- or: existing value --");
        Optional<String> unchanged = present.or(
            OptionalOrFallbackExample::findUnusedFallback
        );
        System.out.println("result=" + unchanged.orElse("none"));
    }
}
~~~

Compile and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all OptionalOrFallbackExample.java
java OptionalOrFallbackExample
~~~

Exact stdout output:

~~~text
-- orElse: direct default --
evaluate direct default
result=cache
-- orElseGet: supplier default --
result=cache
-- orElseGet on empty --
evaluate lazy default
result=lazy
-- or: Optional fallback chain --
lookup first fallback
lookup second fallback
result=secondary
-- or: existing value --
result=cache
~~~

Analysis:

1. `orElse` calls `createDirectDefault()` immediately when evaluating its argument, even though the `Optional` holds `cache`.
2. `orElseGet` does not call `createLazyDefault()` when the `Optional` holds a value.
3. When the `Optional` is empty, `orElseGet` invokes the `Supplier` and returns `lazy`.
4. The `or` chain calls the first fallback source, receives an empty `Optional`, and only then calls the second source. The second source finds `secondary`.
5. When the initial `Optional` holds `cache`, the `Supplier` of `or` is not called and the existing value is preserved.

The line `lookup unused fallback` does not appear in stdout. This proves that the fallback `Supplier` of `or` does not run when the `Optional` already holds a value.

## 7. Combining with `map`, `flatMap`, and `orElseThrow`

The methods of `Optional` address different steps:

- `map(mapper)`: transforms the value if the `Optional` has one; if empty, the result remains empty.
- `flatMap(mapper)`: calls a function returning an `Optional` and avoids creating nested `Optional`s.
- `or(supplier)`: supplies an alternative `Optional` when the current `Optional` is empty.
- `orElse(value)` and `orElseGet(supplier)`: retrieves the `T` value or a default value.
- `orElseThrow()`: retrieves the value or throws `NoSuchElementException` if empty.
- `orElseThrow(exceptionSupplier)`: retrieves the value or creates and throws an application-specified exception.

Example combining multiple steps:

~~~java
User user = findInCache(userId)
    .or(() -> findInDatabase(userId))
    .orElseThrow(() ->
        new UserNotFoundException(userId)
    );
~~~

The code looks in the cache first, and only then looks in the database. If neither has the user, the program throws a business exception. Unwrapping to `User` happens only at the end of the chain, at the point where the application has decided that not finding the user is an error.

If the mapping function already returns an `Optional`, use `flatMap` to avoid nested `Optional`s:

~~~java
Optional<Address> address = findUser(userId)
    .flatMap(User::primaryAddress);
~~~

If a fallback source for the address is needed:

~~~java
Optional<Address> address = findUser(userId)
    .flatMap(User::primaryAddress)
    .or(() -> findUser(userId).flatMap(User::backupAddress));
~~~

In a real application, if you need to avoid calling `findUser(userId)` twice, keep the `Optional<User>` in a variable and reuse it. The example above focuses on how to compose the APIs.

## 8. Handling `null` and Exceptions in `Supplier`

Different methods have different return contracts:

- `orElse(value)` may return `null` if the `Optional` is empty and the argument is `null`.
- `orElseGet(supplier)` returns the exact `Supplier` result when the `Optional` is empty; if the `Supplier` returns `null`, the result is also `null`.
- `or(supplier)` requires the `Supplier` to return a non-null `Optional`. To represent the absence of a value, return `Optional.empty()`.
- If the `Supplier` throws an unchecked exception when called, that exception propagates to the calling code.
- If the `Optional` has a value, the `Supplier` of `orElseGet` or `or` is not executed. Therefore, errors inside the `Supplier` body do not arise in that case either.

Prefer APIs that return non-null `Optional`s and use `Optional.ofNullable` at boundaries receiving nullable data. Do not return `null` in place of an `Optional`, because doing so defeats the type contract.

## 9. Common Mistakes

- **Using `orElse(expensiveCall())` expecting the function to run only when `Optional` is empty:** wrong. The argument is evaluated before calling the method.
- **Thinking `orElseGet` returns an `Optional`:** wrong. It returns the `T` value produced by the `Supplier`.
- **Using `or` with a `Supplier` returning a `T` value:** type error. The `Supplier` for `or` must return an `Optional`.
- **Assuming `or` automatically turns `null` into an empty `Optional`:** wrong. A `Supplier` returning `null` causes `NullPointerException`.
- **Using `orElse("Guest")` too early:** may lose the "data not found" state that downstream business logic needs to know.
- **Calling a fallback source by pre-computing an `Optional`:** for example, `optional.orElse(findFromDatabase())` is invalid in type because `orElse` expects `T`, and the function call still runs during argument evaluation. Use `or(() -> findFromDatabase())` if the function returns an `Optional`.
- **Nesting multiple `Optional`s with `map`:** if the mapper already returns an `Optional`, use `flatMap` to avoid `Optional<Optional<T>>`.
- **Using `Optional` as a field or parameter everywhere:** `Optional` is primarily suited as a return type to represent possible absence. Follow your project's API conventions when designing fields, parameters, and data structures.

## 10. How to Choose a Method

- Need a simple, already available fallback value: use `orElse(value)`.
- Need to compute a fallback value only when data is missing: use `orElseGet(supplier)`.
- Need to try another data source while keeping the `Optional` state: use `or(supplierOfOptional)`.
- Need to turn missing data into a business error: use `orElseThrow(...)`.
- Need to transform a present value: use `map` or `flatMap`.

Keep `Optional` as long as possible while subsequent processing layers still need to know whether a result exists. Convert to a direct value only at the point where the application has clearly defined how to handle the empty case.

## 11. Official References

- [Optional — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): contracts for `or`, `orElse`, `orElseGet`, `map`, `flatMap`, and `orElseThrow`.
- [Supplier — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Supplier.html): functional interface used to supply values on demand.
- [Java Language Specification — Evaluation Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.7): evaluation order of expressions and method call arguments.
