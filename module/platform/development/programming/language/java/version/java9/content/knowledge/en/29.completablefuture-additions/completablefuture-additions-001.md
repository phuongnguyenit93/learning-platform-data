# Completed Values or Errors via Additional Factories

## 1. What Are Pre-Completed Factories Used For?

`CompletableFuture` typically represents a result that may become available in the future. However, sometimes a program already knows the result at the time an API is created: the data is already available, or an input condition guarantees that the task will fail.

In that case, there is no need to create an asynchronous task just to complete it. You can create a future or stage that already has a result immediately:

- Completed normally with a value.
- Completed exceptionally with an exception.

Java 9 adds the following factories in `CompletableFuture`:

- `failedFuture(Throwable ex)`: creates a `CompletableFuture` that is already completed exceptionally.
- `completedStage(U value)`: creates a `CompletionStage` that is already completed normally.
- `failedStage(Throwable ex)`: creates a `CompletionStage` that is already completed exceptionally.

`completedFuture(U value)` also creates a future that is already completed normally, though this method has existed since Java 8. It is commonly used as a reference point when learning the additional Java 9 factories.

These factories do not run background work themselves, do not create threads, and do not schedule tasks. They simply create an object representing an already known result.

## 2. completedFuture and failedFuture

### completedFuture: an already available normal result

`CompletableFuture.completedFuture(value)` returns a `CompletableFuture` that is already completed normally with the passed value.

```java
CompletableFuture<String> result =
        CompletableFuture.completedFuture("ready");

System.out.println(result.isDone()); // true
System.out.println(result.join());   // ready
```

A `null` value is allowed. A future completed normally with null is still a completed future; null is its result, not a pending or exceptional state.

### failedFuture: an already known error

Since Java 9, `CompletableFuture.failedFuture(exception)` creates a `CompletableFuture` that is already completed exceptionally with the provided exception.

```java
CompletableFuture<String> result =
        CompletableFuture.failedFuture(
                new IllegalStateException("service unavailable"));

System.out.println(result.isDone());                  // true
System.out.println(result.isCompletedExceptionally()); // true
```

The future is completed, but there is no normal value to retrieve. When calling `join()`, it throws `CompletionException`; the root cause is retrieved via `getCause()`. When calling `get()`, the error is wrapped in `ExecutionException`.

```java
try {
    result.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    System.out.println(cause.getMessage());
}
```

The exception argument to `failedFuture` must be non-null. Passing null throws `NullPointerException` immediately at the factory call site.

## 3. completedStage and failedStage

Java 9 also adds two factories that return the `CompletionStage` type:

```java
CompletionStage<String> success =
        CompletableFuture.completedStage("stage ready");

CompletionStage<String> failure =
        CompletableFuture.failedStage(
                new IllegalArgumentException("invalid input"));
```

These two factories have result states analogous to `completedFuture` and `failedFuture`:

- `completedStage(value)` creates a stage that is already completed normally.
- `failedStage(exception)` creates a stage that is already completed exceptionally.
- A normal completion value may be null.
- The exception used for exceptional completion must be non-null.

The important difference is the return type: `CompletionStage<T>`, instead of `CompletableFuture<T>`. A stage is suitable when an API only wants to expose a result that can be chained with operations such as `thenApply`, `thenCompose`, `handle`, or `exceptionally`, without giving the caller control over completing the underlying future.

The stages created by `completedStage` and `failedStage` are minimal CompletionStages. They provide the composition contract of `CompletionStage` and do not expose completion APIs such as `complete` or `completeExceptionally`.

If another API requires a `CompletableFuture`, you can call `toCompletableFuture()` to obtain a future representing the same result. Operating on the returned future does not allow mutating the state of the original minimal stage.

## 4. Choosing a Factory by Return Type

| Factory | Available since | Return type | Initial state |
|---|---|---|---|
| `completedFuture(value)` | Java 8 | `CompletableFuture<T>` | Completed normally |
| `failedFuture(ex)` | Java 9 | `CompletableFuture<T>` | Completed exceptionally |
| `completedStage(value)` | Java 9 | `CompletionStage<T>` | Completed normally |
| `failedStage(ex)` | Java 9 | `CompletionStage<T>` | Completed exceptionally |

Choose according to the API contract:

- If a method declares a return type of `CompletableFuture<T>` and needs to return a result or error immediately, use `completedFuture` or `failedFuture`.
- If a method declares a return type of `CompletionStage<T>` and wants to expose a stage strictly for composition, use `completedStage` or `failedStage`.
- If the work genuinely needs to run asynchronously, use `supplyAsync`, `runAsync`, or an appropriate execution mechanism; pre-completed factories do not replace task scheduling.
- If the result will be completed later by another callback, create `new CompletableFuture<>()` and complete it with `complete` or `completeExceptionally` when the result becomes available.

Do not choose `completedStage` just because its name contains the word “stage”. Look at the return type that the API needs to commit to for callers.

## 5. How Are Errors Propagated Through a Pipeline?

A future that has already completed exceptionally can still be chained. Subsequent stages receive the error state according to the CompletionStage rules:

- `thenApply` only runs when the previous stage completes normally.
- `thenCompose` likewise only invokes the mapping function when there is a normal result.
- `exceptionally` can turn an error into a fallback value.
- `handle` is called for both normal and exceptional results.
- `whenComplete` is suitable for observing the result or error; it is not an error-recovery operation in the way `exceptionally` is.

Error recovery example:

```java
CompletableFuture<String> request =
        CompletableFuture.failedFuture(
                new IllegalStateException("offline"));

CompletableFuture<String> recovered =
        request.exceptionally(error -> "cached value");

System.out.println(recovered.join()); // cached value
```

`exceptionally` creates a subsequent stage. It does not alter the history of the initial future: `request` remains completed exceptionally, while `recovered` completes normally with the fallback value.

If not recovered, the error continues propagating through dependent stages. When `join()` or `get()` is eventually called, the caller observes the error through the corresponding wrapper.

## 6. Runnable Java Example: All Four Factories and Error Recovery

The program below compares the normal factory, the exceptional factory, and the two factories that return `CompletionStage`. It also tests minimal stage behavior, null handling, and recovery with `exceptionally`.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;

public class CompletionFactoriesDemo {
    public static void main(String[] args) {
        CompletableFuture<String> completed =
                CompletableFuture.completedFuture("ready");
        System.out.println("completedFuture done = " + completed.isDone());
        System.out.println("completedFuture value = " + completed.join());

        CompletableFuture<String> failed = CompletableFuture.failedFuture(
                new IllegalStateException("disk unavailable"));
        System.out.println("failedFuture done = " + failed.isDone());
        System.out.println("failedFuture exceptional = "
                + failed.isCompletedExceptionally());
        try {
            failed.join();
        } catch (CompletionException ex) {
            System.out.println("failedFuture cause = "
                    + ex.getCause().getClass().getSimpleName() + ": "
                    + ex.getCause().getMessage());
        }

        CompletionStage<String> completedStage =
                CompletableFuture.completedStage("stage ready");
        CompletionStage<String> failedStage = CompletableFuture.failedStage(
                new IllegalArgumentException("invalid input"));
        System.out.println("completedStage value = "
                + completedStage.toCompletableFuture().join());
        System.out.println("failedStage exceptional = "
                + failedStage.toCompletableFuture().isCompletedExceptionally());
        try {
            failedStage.toCompletableFuture().join();
        } catch (CompletionException ex) {
            System.out.println("failedStage cause = "
                    + ex.getCause().getClass().getSimpleName() + ": "
                    + ex.getCause().getMessage());
        }

        CompletableFuture<String> stageView =
                completedStage.toCompletableFuture();
        System.out.println("stage view complete accepted = "
                + stageView.complete("replacement"));
        System.out.println("stage original value = "
                + completedStage.toCompletableFuture().join());

        String recovered = failed.exceptionally(error -> "fallback").join();
        System.out.println("recovered value = " + recovered);

        System.out.println("completedFuture null = "
                + (CompletableFuture.completedFuture(null).join() == null));
        System.out.println("completedStage null = "
                + (CompletableFuture.completedStage(null)
                        .toCompletableFuture().join() == null));

        try {
            CompletableFuture.failedFuture(null);
        } catch (NullPointerException ex) {
            System.out.println("failedFuture null cause = NullPointerException");
        }
        try {
            CompletableFuture.failedStage(null);
        } catch (NullPointerException ex) {
            System.out.println("failedStage null cause = NullPointerException");
        }
    }
}
```

Save the source code in `CompletionFactoriesDemo.java`, then compile and run with Java 17 or later:

```bash
javac --release 17 -Xlint:all CompletionFactoriesDemo.java
java CompletionFactoriesDemo
```

Output:

```text
completedFuture done = true
completedFuture value = ready
failedFuture done = true
failedFuture exceptional = true
failedFuture cause = IllegalStateException: disk unavailable
completedStage value = stage ready
failedStage exceptional = true
failedStage cause = IllegalArgumentException: invalid input
stage view complete accepted = false
stage original value = stage ready
recovered value = fallback
completedFuture null = true
completedStage null = true
failedFuture null cause = NullPointerException
failedStage null cause = NullPointerException
```

The future obtained from `completedStage.toCompletableFuture()` is already completed with the initial stage value, so the `complete("replacement")` call returns false. The original stage still holds the `"stage ready"` result. The example was compiled with `javac --release 17 -Xlint:all` and stdout was verified.

## 7. Comparing Factories with Manually Completing a CompletableFuture

You can create a pending future and complete it manually:

```java
CompletableFuture<String> result = new CompletableFuture<>();

if (valid) {
    result.complete("ready");
} else {
    result.completeExceptionally(
            new IllegalArgumentException("invalid"));
}
```

This approach is appropriate when the result only appears after another callback or event. However, if the result is already known at creation time, a factory makes the intent clearer:

```java
return valid
        ? CompletableFuture.completedFuture("ready")
        : CompletableFuture.failedFuture(
                new IllegalArgumentException("invalid"));
```

A factory does not create a pending window during which other code could complete it later. The returned object already has a result as soon as the caller receives it.

It is also important to distinguish returning a failed future from throwing an exception synchronously:

```java
CompletionStage<String> load(boolean valid) {
    if (!valid) {
        return CompletableFuture.failedStage(
                new IllegalArgumentException("invalid"));
    }
    return CompletableFuture.completedStage("ready");
}
```

In this example, the `load` method returns normally with a stage that is already completed exceptionally. The caller can chain `exceptionally` or `handle` onto that stage. If the method throws an exception directly before returning, the caller must handle the error immediately at the method call site, before receiving a stage.

## 8. Common Mistakes

- **Confusing a completed future with a successful future:** `isDone()` returns true for both normal and exceptional results. Use `isCompletedExceptionally()` or observe the result appropriately.
- **Assuming failedFuture throws an exception immediately:** the factory returns a future that is already completed exceptionally; the error is observed when calling `join`, `get`, or chaining stages.
- **Forgetting the exception wrapper:** `join()` throws `CompletionException`, while `get()` throws `ExecutionException`; inspect the cause via `getCause()`.
- **Using null as the exception:** `failedFuture(null)` and `failedStage(null)` throw `NullPointerException` immediately upon creation.
- **Assuming completed factories do not accept null:** `completedFuture(null)` and `completedStage(null)` are valid; distinguish null as a result value.
- **Returning CompletableFuture when you only want to expose CompletionStage:** the API may accidentally expose completion control methods to the caller. If the contract only needs composition, consider returning `CompletionStage` via `completedStage` or `failedStage`.
- **Using a factory instead of an asynchronous task:** factories only wrap an already available result; they do not run background work.
- **Assuming exceptionally modifies the initial future:** the recovery method creates a new stage; the original future retains its exceptional state.

## 9. Factory Selection Checklist

1. Is the result already known immediately, or will it only appear after a task runs?
2. Is the result normal or exceptional?
3. Does the API need to return `CompletableFuture<T>` or only `CompletionStage<T>`?
4. If it is an error, is the exception non-null and does it accurately describe the cause?
5. Does the caller need to observe the error, propagate the error, or recover into a value?
6. Are you checking for success using `isDone()` instead of checking the exceptional/result state?
7. Are you confusing returning a failed stage with throwing a synchronous exception?

The Java 9 factories help represent a known value or error with the right Completion API abstraction. Use `failedFuture` and `completedFuture` when the contract requires a CompletableFuture; use `failedStage` and `completedStage` when you only need to expose a CompletionStage for callers to continue composing results.