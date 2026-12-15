# Effects of Methods That Return the Same CompletableFuture

In Java 9, several methods on **CompletableFuture** operate on the current future itself and return that very same object. The notable methods are **completeAsync()**, **orTimeout()**, and **completeOnTimeout()**.

The key point lies in object identity: the return value is not an independent future representing the result of a new step. It is the same instance as the initial future. Consequently, every variable referencing that instance observes the same completion state, the same result, or the same error.

This differs from pipeline chaining methods such as thenApply() or handle(), which create a new dependent future.

## 1. Identifying Methods That Return the Same Future

Three Java 9 methods to remember:

| Method | Effect on the current future | Return value |
|---|---|---|
| completeAsync(Supplier) | Requests completing the future with the result of an asynchronously evaluated Supplier | The current future itself |
| orTimeout(timeout, unit) | If not completed before the deadline, completes the current future with TimeoutException | The current future itself |
| completeOnTimeout(value, timeout, unit) | If not completed before the deadline, completes the current future normally with a fallback value | The current future itself |

All three methods return type CompletableFuture<T> and return the `this` reference. You can verify this with the `==` operator:

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

CompletableFuture<String> returned =
        future.completeOnTimeout("fallback", 1, TimeUnit.SECONDS);

System.out.println(returned == future);
~~~

The result is true. That shows `returned` and `future` are two variables referencing the same object.

## 2. completeAsync(): Completing the Same Future with a Supplier

completeAsync() asks CompletableFuture to obtain a result from a Supplier and use that result to complete the current future.

There are two overloads:

~~~java
future.completeAsync(supplier);
future.completeAsync(supplier, executor);
~~~

- The first overload uses CompletableFuture's default executor.
- The second overload uses the Executor provided by the application.
- The Supplier returns the value used to complete the future.
- If the Supplier throws an exception, the future is completed exceptionally.
- The method returns the original future itself; it does not create a separate result future.

Example:

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

CompletableFuture<String> returned =
        future.completeAsync(() -> "loaded");

System.out.println(returned == future);
System.out.println(future.join());
~~~

Output:

~~~text
true
loaded
~~~

completeAsync() is not a transformation that creates a new stage like thenApply(). It requests completing the very future on which it is called. If the future has already been completed beforehand, a subsequent completion does not replace the established result via normal completion operations.

When you need control over where the Supplier runs, pass an explicit Executor. The Executor determines how the task executes; do not assume the Supplier always runs on a specific thread.

## 3. orTimeout(): Setting a Deadline on the Same Future

orTimeout(long timeout, TimeUnit unit) sets a completion deadline on the current future.

~~~java
CompletableFuture<String> future = new CompletableFuture<>();

CompletableFuture<String> returned =
        future.orTimeout(2, TimeUnit.SECONDS);
~~~

If the future has not completed when the deadline expires, that same future is completed exceptionally with TimeoutException.

Points to remember:

- The method returns the future on which it was called.
- TimeoutException becomes the cause of the exceptional completion state.
- If the future has already completed before the deadline, the timeout does not alter the existing result.
- Dependent stages attached to this future will receive the corresponding result or error when the future completes.
- The timeout does not create an independent copy of the future.

When retrieving the result with join(), the error is typically wrapped in CompletionException and the cause can be read with getCause(). When using get(), the error is represented via ExecutionException.

Example:

~~~java
CompletableFuture<String> request = new CompletableFuture<>();

request.orTimeout(1, TimeUnit.SECONDS);

try {
    System.out.println(request.join());
} catch (CompletionException exception) {
    System.out.println(exception.getCause().getClass().getSimpleName());
}
~~~

If `request` is not completed within one second, the printed output is:

~~~text
TimeoutException
~~~

## 4. completeOnTimeout(): Using a Fallback Value on the Same Future

completeOnTimeout(T value, long timeout, TimeUnit unit) also sets a deadline, but its behavior upon expiration differs from orTimeout().

If the future has not completed before the deadline, the method completes that same future normally with the passed fallback value.

~~~java
CompletableFuture<String> request = new CompletableFuture<>();

CompletableFuture<String> returned =
        request.completeOnTimeout("default response", 2, TimeUnit.SECONDS);

System.out.println(returned == request);
System.out.println(request.join());
~~~

If no real result arrives before the deadline, the output is:

~~~text
true
default response
~~~

If `request` completes before the deadline, the fallback value does not overwrite the real result. Therefore, completeOnTimeout() is appropriate when the application accepts a default value if the work takes longer than allowed.

Comparing the two timeout methods:

| Scenario | orTimeout() | completeOnTimeout() |
|---|---|---|
| Future completes before deadline | Preserves existing result | Preserves existing result |
| Future incomplete at expiration | Completes exceptionally with TimeoutException | Completes normally with fallback value |
| Affected instance | Current future | Current future |
| Return type | CompletableFuture<T> | CompletableFuture<T> |

## 5. Effects on Aliased Variables and Dependent Stages

Because the method returns the same instance, every variable referencing that future sees the same completion state.

~~~java
CompletableFuture<String> original = new CompletableFuture<>();
CompletableFuture<String> alias = original.orTimeout(1, TimeUnit.SECONDS);

System.out.println(alias == original);
~~~

If a timeout occurs, both `original` and `alias` observe the same exceptionally completed future. No copy is created so that only `alias` would time out.

Dependent stages created before or after also depend on the completion outcome of the source future:

~~~java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> length = source.thenApply(String::length);

source.completeOnTimeout("fallback", 1, TimeUnit.SECONDS);
~~~

If the timeout completes `source` with the fallback, the `length` stage receives the fallback string and computes the corresponding length.

However, the dependent stage is a different CompletableFuture object. Completing `source` triggers the dependent stage; it does not turn that stage into the same instance as `source`.

## 6. Distinguishing Methods That Return `this` from Methods That Create a New Future

Not every method returning CompletableFuture returns the original future.

| Group | Examples | Object relationship |
|---|---|---|
| Returns the same future | completeAsync(), orTimeout(), completeOnTimeout() | Same instance |
| Creates a dependent future | thenApply(), thenCompose(), thenCombine(), handle(), whenComplete(), exceptionally() | New future depending on the previous future |
| Creates a copy future | copy() | New future receiving result or error from the source future |
| Returns a restricted CompletionStage | minimalCompletionStage() | Separate CompletionStage view, not the same CompletableFuture |

Example with thenApply():

~~~java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("Java");

CompletableFuture<Integer> dependent =
        source.thenApply(String::length);

System.out.println(dependent == source);
System.out.println(dependent.join());
System.out.println(source.join());
~~~

Output:

~~~text
false
4
Java
~~~

thenApply() creates a dependent future holding the transformed value. `source` still holds the result `Java`; `dependent` holds the result `4`.

By contrast, orTimeout() acts on the exact future it is called on. This difference matters when a future is shared across multiple components in an application.

## 7. Choosing Where to Place Timeouts in a Pipeline

Where orTimeout() is called determines which future is time-bounded.

~~~java
CompletableFuture<String> source = loadData();

source.orTimeout(2, TimeUnit.SECONDS);
CompletableFuture<Integer> derived =
        source.thenApply(String::length);
~~~

Here the timeout is placed on `source`. If `source` times out, `derived` also completes exceptionally because it depends on `source`.

Conversely:

~~~java
CompletableFuture<String> source = loadData();

CompletableFuture<Integer> derived =
        source.thenApply(String::length)
              .orTimeout(2, TimeUnit.SECONDS);
~~~

Here the timeout is placed on `derived`. `source` does not have a timeout applied directly; only the transformed stage is time-bounded.

If you want to apply a separate timeout to one branch without mutating a shared future, create a copy first:

~~~java
CompletableFuture<String> shared = loadData();

CompletableFuture<String> branch =
        shared.copy().orTimeout(2, TimeUnit.SECONDS);
~~~

copy() creates a different CompletableFuture. The timeout applies to `branch`, while `shared` keeps its own completion policy. When `shared` completes, its result or error is propagated to the copy if the copy has not completed earlier.

## 8. Completion Races and Important Caveats

A future can receive completion requests from multiple sources:

- The Supplier of completeAsync().
- A real result from complete(value).
- An error from completeExceptionally(exception).
- A timeout from orTimeout().
- A fallback value from completeOnTimeout().
- Cancellation via cancel().

Normal completion operations compete to set the result. Once a future has completed, subsequent normal completions do not replace the existing result. Therefore, if a real result arrives near the timeout instant, whichever operation completes successfully first determines the future's state.

Some caveats:

- **Timeout acts on the object:** if the future is shared, every component using the same instance experiences the timeout outcome.
- **Do not assume exact real-time timeout precision:** execution of the timeout task also depends on the scheduler and runtime load.
- **Do not call join() indiscriminately on threads needing fast responsiveness:** join() blocks the current thread until the future completes.
- **Suppliers can fail:** an exception thrown in the Supplier of completeAsync() completes the future exceptionally.
- **Do not confuse cancel() with timeout:** cancel() completes the future in the cancelled state, whereas orTimeout() uses TimeoutException.
- **Be cautious with obtrudeValue() and obtrudeException():** these methods forcibly set the result on the current future and return void. They can alter the result observed via get()/join() after the future has already completed, but do not recompute already executed dependent stages.

## 9. Complete Example: Checking Identity and Effects of Each Method

Save the program as **SameFutureMethodsDemo.java**. The example uses Java 9 APIs and can be compiled with Java 9 or later.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;

public class SameFutureMethodsDemo {
    public static void main(String[] args) {
        CompletableFuture<String> asyncFuture = new CompletableFuture<>();
        CompletableFuture<String> asyncReturned =
                asyncFuture.completeAsync(() -> "loaded");
        System.out.println("completeAsync same instance: " +
                (asyncReturned == asyncFuture));
        System.out.println("completeAsync value: " + asyncFuture.join());

        CompletableFuture<String> timeoutFuture = new CompletableFuture<>();
        CompletableFuture<String> timeoutReturned =
                timeoutFuture.orTimeout(0, TimeUnit.MILLISECONDS);
        System.out.println("orTimeout same instance: " +
                (timeoutReturned == timeoutFuture));
        try {
            timeoutFuture.join();
        } catch (CompletionException exception) {
            System.out.println("orTimeout outcome: " +
                    exception.getCause().getClass().getSimpleName());
        }

        CompletableFuture<String> fallbackFuture = new CompletableFuture<>();
        CompletableFuture<String> fallbackReturned =
                fallbackFuture.completeOnTimeout(
                        "fallback", 0, TimeUnit.MILLISECONDS);
        System.out.println("completeOnTimeout same instance: " +
                (fallbackReturned == fallbackFuture));
        System.out.println("completeOnTimeout value: " + fallbackFuture.join());

        CompletableFuture<String> source =
                CompletableFuture.completedFuture("Java");
        CompletableFuture<Integer> dependent =
                source.thenApply(String::length);
        System.out.println("thenApply creates different instance: " +
                ((Object) dependent != source));
        System.out.println("dependent value: " + dependent.join());
        System.out.println("source value remains: " + source.join());
    }
}
~~~

Compile and run:

~~~bash
javac --release 9 SameFutureMethodsDemo.java
java SameFutureMethodsDemo
~~~

Stdout output:

~~~text
completeAsync same instance: true
completeAsync value: loaded
orTimeout same instance: true
orTimeout outcome: TimeoutException
completeOnTimeout same instance: true
completeOnTimeout value: fallback
thenApply creates different instance: true
dependent value: 4
source value remains: Java
~~~

The output shows that the three methods completeAsync(), orTimeout(), and completeOnTimeout() return the exact instance they were called on. thenApply() creates another dependent future, while the source future preserves its initial result.

## 10. Takeaways

- completeAsync(), orTimeout(), and completeOnTimeout() were introduced in Java 9 and return the same current CompletableFuture.
- Assigning the return value of these methods to another variable does not create a copy; both variables reference the same object.
- completeAsync() asks a Supplier to complete the current future with the Supplier's result or exception.
- orTimeout() completes the current future exceptionally with TimeoutException if the deadline arrives before a result.
- completeOnTimeout() completes the current future normally with a fallback value if the deadline arrives before a result.
- Dependent stages receive the result or error from the source future, yet are distinct futures.
- Where a timeout is placed in a pipeline determines which stage is time-bounded.
- Use copy() if you need a separate future to apply an independent timeout policy.
- Completion operations can race; the first successful completion usually determines the future's state.