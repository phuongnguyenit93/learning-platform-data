# Copying via copy() and Limiting Mutation via minimalCompletionStage() in Java

## Objectives

Since Java 9, **CompletableFuture** provides two useful methods when sharing an asynchronous task with external code:

- **copy()** creates a new CompletableFuture that receives the completion result or error from the source future.
- **minimalCompletionStage()** creates a minimal CompletionStage so recipients can use composition operations without being directly handed the state-mutating methods of the source CompletableFuture.

Both methods help control ownership when publishing asynchronous results, though they differ in return type and level of protection. This lesson explains their behavior, API selection, and limitations to keep in mind in Java 17+.

## 1. The Problem with Returning CompletableFuture Directly

A **CompletableFuture<T>** both represents a result that will become available in the future and allows callers to affect its completion state.

Recipients can call methods such as:

- **complete(value)** to complete the future themselves.
- **completeExceptionally(error)** to complete it with an error.
- **cancel(mayInterruptIfRunning)** to cancel the future.
- **obtrudeValue(value)** or **obtrudeException(error)** to overwrite the observed result.
- **orTimeout(...)** and **completeOnTimeout(...)** to apply a timeout policy to that future itself.

If a class returns its internal future directly, callers can complete or cancel the future before the real work finishes. That mutates the object owned by the class and can break the logic of other components using the same future.

Example of the risk:

```java
CompletableFuture<String> internal = startRequest();

// Do not publish directly if the caller must not be allowed
// to control the completion state of internal.
return internal;
```

If the caller invokes **complete("fake result")**, the internal future can be completed with a value chosen by the caller. Callbacks attached to the same future will also observe that result.

Java 9 adds **copy()** and **minimalCompletionStage()** to establish a boundary between the future owned by a class and the object published to recipients.

## 2. CompletableFuture.copy()

**copy()** returns a new **CompletableFuture<T>**. The new future is completed with the same result or error when the source future completes.

Example:

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> copy = source.copy();

source.complete("server result");

System.out.println(source.join());
System.out.println(copy.join());
```

Stdout:

```text
server result
server result
```

The two futures have separate completion states. When the source completes first, the copy receives the corresponding result. However, because the return type is still **CompletableFuture<T>**, the recipient can complete the copy using CompletableFuture methods.

### Completing the copy does not complete the source

The following example intentionally completes the copy before the source has a result:

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> copy = source.copy();

copy.complete("local result");
source.complete("server result");

System.out.println(source.join());
System.out.println(copy.join());
```

Stdout:

```text
server result
local result
```

Because the copy was already completed with its own value, the later completion from the source does not change the copy's result. Conversely, completing the copy does not alter the source future.

This means **copy() is not an immutable view**. It creates an independent CompletableFuture that the recipient can still control. Its purpose is to protect the source future's state from operations performed on the copy.

### When to use copy()?

Use **copy()** when the recipient requires an object of type CompletableFuture, such as for compatibility with an existing API or when callers need a future they can complete or cancel independently.

Mutating operations on the copy do not alter the source's completion state. Still, keep in mind that the copy itself remains a mutable CompletableFuture.

## 3. CompletableFuture.minimalCompletionStage()

**minimalCompletionStage()** returns **CompletionStage<T>**. This is a smaller interface than CompletableFuture, focused on composing and observing asynchronous results.

CompletionStage provides operations such as:

- **thenApply()**, **thenAccept()**, **thenRun()**.
- **thenCompose()** to chain another asynchronous task.
- **thenCombine()**, **thenAcceptBoth()** to combine two stages.
- **exceptionally()**, **handle()**, **whenComplete()** to handle errors or observe results.

CompletionStage does not expose CompletableFuture-specific state-mutating methods such as **complete()**, **cancel()**, or **obtrudeValue()**.

Example:

```java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("server result");

CompletionStage<String> view = source.minimalCompletionStage();

CompletionStage<Integer> length =
        view.thenApply(String::length);

System.out.println(length.toCompletableFuture().join());
```

Stdout:

```text
13
```

The recipient can continue building asynchronous pipelines without receiving the source's CompletableFuture type directly.

### Do not cast the view to CompletableFuture

Do not write logic assuming the object returned by **minimalCompletionStage()** can be safely cast to CompletableFuture. The API contract returns CompletionStage and only promises the operations of that abstraction.

Keep the **CompletionStage<T>** type in your API signature if the goal is to expose a stage for observation/composition. Do not use casts to try to regain permission to mutate the source future's state.

## 4. toCompletableFuture() on a Minimal Stage

CompletionStage has a **toCompletableFuture()** method to support interoperability with APIs requiring CompletableFuture.

When calling this method on a minimal stage, the recipient receives a separate CompletableFuture that can be manipulated independently. Completing or cancelling the converted future does not alter the source future.

Example:

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletionStage<String> view = source.minimalCompletionStage();

CompletableFuture<String> detached = view.toCompletableFuture();

detached.complete("local result");
source.complete("server result");

System.out.println(source.join());
System.out.println(view.toCompletableFuture().join());
System.out.println(detached.join());
```

Stdout:

```text
server result
server result
local result
```

In this example:

1. **source** is the future owned by the class.
2. **view** is the published minimal CompletionStage.
3. **detached** is the CompletableFuture created for compatibility with an API requiring that type.
4. The caller completes **detached** with its own value.
5. The source future still completes with the real result; the view continues reflecting the source's result.

Each call to **toCompletableFuture()** on a minimal stage may create a separate converted future. Do not use it to obtain a reference to the source object or assume repeated calls return the same object.

## 5. Comparing copy() and minimalCompletionStage()

| Criterion | **copy()** | **minimalCompletionStage()** |
|---|---|---|
| Available since | Java 9 | Java 9 |
| Return type | **CompletableFuture<T>** | **CompletionStage<T>** |
| Purpose | Create an independently completable future | Expose a stage with a minimal API |
| Recipient can call thenApply/thenCompose | Yes | Yes |
| Recipient can call complete/cancel directly on return value | Yes | Not through the CompletionStage type |
| Recipient can obtain a separate CompletableFuture | Already a CompletableFuture | Via **toCompletableFuture()** |
| Does mutating the returned object complete the source? | No | No; the converted future is also independent |

### Selection rules

- Choose **copy()** when the API contract must return CompletableFuture and callers are allowed to manage the copy's state.
- Choose **minimalCompletionStage()** when you only want to expose result composition/observation capabilities and want to limit the API surface visible to callers.
- Keep the source future inside the owning class when callers should not have permission to complete or cancel it.
- If an API needs to return CompletionStage, there is no need to convert to CompletableFuture just to use **thenApply()** or **thenCompose()**, because those operations are already on CompletionStage.

## 6. Service API Design Example

A service can hold an internal CompletableFuture and publish only a CompletionStage:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class UserService {
    private final CompletableFuture<String> userResult =
            CompletableFuture.supplyAsync(() -> "Ada");

    public CompletionStage<String> findUser() {
        return userResult.minimalCompletionStage();
    }
}
```

Caller usage:

```java
CompletionStage<Integer> nameLength =
        userService.findUser().thenApply(String::length);
```

The caller can compose the stage into their pipeline. The API signature does not directly hand out the state-mutating methods of the internal CompletableFuture.

If the caller genuinely needs a CompletableFuture to integrate with another library, the API can deliberately provide a copy:

```java
public CompletableFuture<String> findUserFuture() {
    return userResult.copy();
}
```

Choose a clear contract: CompletionStage for composition-oriented APIs; a copied CompletableFuture for APIs requiring a concrete future type and allowing callers to operate on that copy independently.

## 7. Important Limitation: This Is Not a Deep Copy

**copy()** copies the completion state of the future, not a deep copy of the object stored as the result.

Example:

```java
CompletableFuture<List<String>> source =
        CompletableFuture.completedFuture(
                new ArrayList<>(List.of("Ada")));

CompletableFuture<List<String>> copy = source.copy();

copy.join().add("Grace");

System.out.println(source.join());
```

Stdout:

```text
[Ada, Grace]
```

Both futures hold the same reference to one List. Mutating the List through the copy is still visible through the source.

**minimalCompletionStage()** does not automatically copy the result object either. It restricts operations on the stage; it does not make object T immutable.

If the result is a mutable object and callers must not modify shared data, apply additional measures at the data layer:

- Return an immutable object.
- Create a defensive copy of the result before publishing.
- Use an immutable collection or an appropriate collection copy.
- Design a DTO containing only data callers cannot mutate.

Protecting the future's completion state and protecting the result object are two separate requirements.

## 8. Handling Exceptions, Cancellation, and Timeouts

An error result from the source future is also propagated to the copy or minimal stage when the source completes with an exception. Callers should use CompletionStage operations to handle errors:

```java
CompletionStage<String> safeView = source.minimalCompletionStage();

CompletionStage<String> recovered = safeView.exceptionally(error -> {
    return "fallback";
});
```

Because **copy()** returns an independent CompletableFuture, callers can cancel or apply a timeout to the copy. Those operations affect the copy and do not automatically cancel the source task.

Similarly, if a caller invokes **toCompletableFuture().cancel(...)** on a minimal stage, the cancellation applies to the converted future the caller received. It must not be assumed that the source task or the internal CompletableFuture has been cancelled.

This is especially important for I/O tasks or background work: cancelling a representative future does not necessarily stop the actual running work. To stop the task, the application needs a separate cancellation mechanism appropriate to the source of the work.

If a timeout should only bound one caller's wait time, apply the timeout to the copy or converted future. If the timeout is the source task's own policy, the owning class must apply it to the source future according to the service contract.

## 9. Complete Java Example

The following example illustrates completing a copy independently, converting a minimal stage into a separate future, and the case where a copy receives the result from the source.

Create the file **CopyAndMinimalStageDemo.java**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class CopyAndMinimalStageDemo {
    public static void main(String[] args) {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> copy = source.copy();
        CompletionStage<String> minimal =
                source.minimalCompletionStage();
        CompletableFuture<String> detached =
                minimal.toCompletableFuture();

        copy.complete("copy-local");
        detached.complete("detached-local");
        source.complete("source-result");

        System.out.println("source: " + source.join());
        System.out.println("copy: " + copy.join());
        System.out.println("minimal stage: "
                + minimal.toCompletableFuture().join());
        System.out.println("detached future: " + detached.join());

        CompletableFuture<String> anotherSource =
                new CompletableFuture<>();
        CompletableFuture<String> anotherCopy = anotherSource.copy();

        anotherSource.complete("propagated");
        System.out.println("copy follows source: " + anotherCopy.join());

        CompletableFuture<String> protectedSource =
                new CompletableFuture<>();
        CompletionStage<String> protectedView =
                protectedSource.minimalCompletionStage();

        protectedSource.complete("published");
        System.out.println("minimal view follows source: "
                + protectedView.toCompletableFuture().join());
    }
}
```

Compile and run on Java 17+:

```bash
javac --release 17 CopyAndMinimalStageDemo.java
java CopyAndMinimalStageDemo
```

Exact stdout:

```text
source: source-result
copy: copy-local
minimal stage: source-result
detached future: detached-local
copy follows source: propagated
minimal view follows source: published
```

The output shows that the copy and the converted future can be completed independently by the caller. If the caller does not complete the copy first, the copy receives the result from the source. The minimal stage still reflects the source's result and does not directly expose the internal future.

## 10. Common Mistakes

1. **Assuming copy() is immutable**: copy returns a CompletableFuture that the caller can independently complete, cancel, or apply a timeout to.
2. **Assuming completing the copy completes the source**: the two objects have independent completion states; completing the copy does not alter the source.
3. **Assuming minimalCompletionStage() returns CompletableFuture**: the return type is CompletionStage. Respect this abstraction and do not cast.
4. **Assuming toCompletableFuture() returns the source future**: for a minimal stage, the converted future is a separate object for API compatibility.
5. **Assuming the two methods deep-copy the result**: object T may still be the same mutable reference.
6. **Assuming cancelling the copy stops the source task**: cancelling the copy does not automatically cancel background work or the source future.
7. **Using CompletableFuture when callers only need composition**: CompletionStage already provides thenApply, thenCompose, thenCombine, and error-handling operations.
8. **Using minimalCompletionStage() and then casting to gain complete access**: doing so defeats the purpose of restricting the API surface and is not guaranteed by the CompletionStage contract.

## Conclusion

**copy()** creates an independent CompletableFuture that can receive results from the source while also allowing callers to complete it separately. **minimalCompletionStage()** publishes a minimal CompletionStage, suitable when callers only need to compose or observe results without directly controlling the internal CompletableFuture.

Choose based on the API contract: use copy when a separate CompletableFuture is needed; use minimalCompletionStage when you want to expose a stage with a smaller surface area. Both only isolate completion state; neither deep-copies the result object nor automatically stops background work when the copy is cancelled.