# `newIncompleteFuture` and `defaultExecutor` When Extending the Class

Since Java 9, `CompletableFuture` provides two overridable methods so subclasses can control how dependent stages are created and how asynchronous tasks are scheduled: `newIncompleteFuture()` and `defaultExecutor()`. These two hooks solve two different problems. One hook determines **the object type of a new stage**; the other determines **the default executor for async methods without an explicit executor**.

When building a subclass with custom configuration, such as a dedicated executor or metadata attached to the future, you usually need to override both. If you override only one method, the stage chain can lose the subclass type or fall back to `CompletableFuture`'s default executor at a later step.

## 1. Context: `CompletableFuture` Creates Many Stages

`CompletableFuture<T>` is both a completable `Future<T>` and an implementation of `CompletionStage<T>`. Methods such as `thenApply`, `thenCompose`, `handle`, and `whenComplete` create a dependent stage to represent the next processing step.

Example:

```java
CompletableFuture<String> result = CompletableFuture
    .supplyAsync(() -> 21)
    .thenApply(value -> value * 2)
    .thenApply(Object::toString);
```

Each step returns a new future. If an application extends `CompletableFuture` into a custom class, yet subsequent steps revert to the base `CompletableFuture` type, the subclass's custom configuration or behavior may no longer be preserved across the entire chain.

Java 9 provides `newIncompleteFuture()` so subclasses can control the creation of new stages. `defaultExecutor()` lets subclasses choose the executor used by async methods that do not take an executor parameter.

## 2. `newIncompleteFuture()` — Preserving the Subclass Type for New Stages

Signature:

```java
public <U> CompletableFuture<U> newIncompleteFuture()
```

This method creates a new `CompletableFuture<U>` in the incomplete state. Instance methods of `CompletionStage` that need to create a dependent stage use this hook to obtain the result object.

The default implementation of `CompletableFuture` creates a base `CompletableFuture`. A subclass can override it to return an instance of the subclass itself, ensuring subsequent operations continue using the extended implementation.

Minimal example:

```java
class AppFuture<T> extends CompletableFuture<T> {
    @Override
    public <U> CompletableFuture<U> newIncompleteFuture() {
        return new AppFuture<U>();
    }
}
```

When calling:

```java
AppFuture<Integer> source = new AppFuture<>();
CompletableFuture<String> next = source.thenApply(Object::toString);
```

`next` is created via `newIncompleteFuture()`, so it is also an `AppFuture`. The declared variable type can remain `CompletableFuture<String>`, while the actual object retains the subclass implementation.

### Why must it return an incomplete future?

`newIncompleteFuture()` provides the container for a new stage's result. The logic of the operation itself—such as `thenApply` or `thenCompose`—will complete that container when the dependency condition is satisfied.

Do not return `this`, an already completed future, or a future shared across multiple stages. Each dependent stage needs an independent result; sharing an object can cause branches to overwrite or observe the same completion unexpectedly.

### Carrying subclass configuration to new stages

If a subclass holds immutable configuration such as an executor, trace context, or processing policy, the override should pass the required configuration to the new instance:

```java
class AppFuture<T> extends CompletableFuture<T> {
    private final Executor executor;

    AppFuture(Executor executor) {
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    @Override
    public <U> CompletableFuture<U> newIncompleteFuture() {
        return new AppFuture<U>(executor);
    }
}
```

This example keeps the same executor for the new stage. If the subclass has additional configuration, clearly identify which configuration needs to be inherited and pass it via the constructor. Avoid creating a new executor inside every hook invocation, as a long chain can create many stages.

## 3. `defaultExecutor()` — Choosing the Executor for Async Methods

Signature:

```java
public Executor defaultExecutor()
```

This method returns the default executor used by asynchronous methods that do not accept an explicit executor. The base `CompletableFuture` uses `ForkJoinPool.commonPool()` when the common pool supports parallelism of at least two; otherwise, it uses an executor that creates a new thread per task. Subclasses can override it to select a different executor.

Example:

```java
class AppFuture<T> extends CompletableFuture<T> {
    private final Executor executor;

    AppFuture(Executor executor) {
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    @Override
    public Executor defaultExecutor() {
        return executor;
    }
}
```

When calling a method such as `thenApplyAsync(function)` on this instance, the async task uses the executor returned by `defaultExecutor()`.

### Which methods use the default executor?

Async methods without an executor argument, for example:

- `thenApplyAsync(...)`
- `thenAcceptAsync(...)`
- `thenRunAsync(...)`
- `thenCombineAsync(...)`
- `thenComposeAsync(...)`
- `handleAsync(...)`
- `whenCompleteAsync(...)`
- `exceptionallyAsync(...)` in Java versions that provide this method.

Synchronous methods such as `thenApply(...)`, `thenCompose(...)`, or `whenComplete(...)` are not scheduled via `defaultExecutor()`. Synchronous actions may run on the thread completing the previous stage or the thread triggering registration if the stage is already completed; do not rely on a specific thread.

### When passing an executor explicitly

Overloads with an executor parameter use the passed executor:

```java
CompletableFuture<String> result = source.thenApplyAsync(
    Object::toString,
    dedicatedExecutor
);
```

In this case, `dedicatedExecutor` determines where the callback executes. `defaultExecutor()` does not override an explicitly passed executor.

## 4. Distinguishing the Responsibilities of the Two Hooks

| Hook | Determines | Does not determine |
| --- | --- | --- |
| `newIncompleteFuture()` | Implementation/object type of a new dependent future | Thread running callbacks |
| `defaultExecutor()` | Default executor for async methods without an executor argument | Object type of a dependent future |

The two hooks complement each other:

1. Override `newIncompleteFuture()` so new stages continue to be instances of the subclass.
2. Override `defaultExecutor()` so async calls without an executor argument use the configured executor.
3. When the new stage creates further stages, the subclass hooks continue preserving both the object type and executor configuration down the chain.

If you override only `defaultExecutor()`, an async callback may run on the right executor, yet the resulting future will still be a base `CompletableFuture` per the default `newIncompleteFuture()` implementation. Subsequent stages on that base future may use the common pool instead of the custom executor.

If you override only `newIncompleteFuture()`, the subclass type is preserved, but async methods without an executor argument still use the base class's default executor policy unless the subclass overrides `defaultExecutor()`.

## 5. Subclass Example Combining Both Methods

The following example creates `RoutedFuture<T>`. Every new dependent stage continues to be a `RoutedFuture`, while async methods without an executor argument use the executor passed to the constructor.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

class RoutedFuture<T> extends CompletableFuture<T> {
    private final Executor executor;

    RoutedFuture(Executor executor) {
        this.executor = Objects.requireNonNull(executor, "executor");
    }

    @Override
    public <U> CompletableFuture<U> newIncompleteFuture() {
        return new RoutedFuture<U>(executor);
    }

    @Override
    public Executor defaultExecutor() {
        return executor;
    }
}
```

Usage:

```java
Executor executor = Executors.newFixedThreadPool(4);
RoutedFuture<Integer> source = new RoutedFuture<>(executor);

CompletableFuture<String> result = source
    .thenApply(value -> value + 1)
    .thenApplyAsync(Object::toString);

source.complete(41);
System.out.println(result.join());
```

Output:

```text
42
```

The stage created from `thenApply` remains a `RoutedFuture`; the subsequent `thenApplyAsync` call on that stage continues using the configured default executor. In a real application, the executor must have clear lifecycle management and be shut down when its owner no longer needs it.

## 6. Complete Program Testing Stage Types and Execution Threads

The program below verifies four things:

1. Synchronous stages preserve the subclass type.
2. Async stages without an executor preserve the subclass type and run on the custom default executor.
3. Async stages with an explicit executor still preserve the subclass type while running on that explicit executor.
4. A stage chain continues preserving the default executor after passing through an intermediate dependent stage.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

public class Main {
    public static void main(String[] args) {
        ExecutorService defaultPool = Executors.newSingleThreadExecutor(
            task -> new Thread(task, "routed-default"));
        ExecutorService explicitPool = Executors.newSingleThreadExecutor(
            task -> new Thread(task, "routed-explicit"));

        try {
            RoutedFuture<Integer> source = new RoutedFuture<>(defaultPool);
            AtomicReference<String> syncThread = new AtomicReference<>();
            AtomicReference<String> defaultAsyncThread = new AtomicReference<>();
            AtomicReference<String> explicitAsyncThread = new AtomicReference<>();
            AtomicReference<String> chainedAsyncThread = new AtomicReference<>();

            CompletableFuture<String> syncStage = source.thenApply(value -> {
                syncThread.set(Thread.currentThread().getName());
                return "sync-" + value;
            });

            CompletableFuture<String> defaultAsyncStage = source.thenApplyAsync(value -> {
                defaultAsyncThread.set(Thread.currentThread().getName());
                return "async-" + value;
            });

            CompletableFuture<String> explicitAsyncStage = source.thenApplyAsync(value -> {
                explicitAsyncThread.set(Thread.currentThread().getName());
                return "explicit-" + value;
            }, explicitPool);

            CompletableFuture<Integer> intermediate = source.thenApply(value -> value + 1);
            CompletableFuture<String> chainedAsyncStage = intermediate.thenApplyAsync(value -> {
                chainedAsyncThread.set(Thread.currentThread().getName());
                return "chain-" + (value * 2);
            });

            check(syncStage instanceof RoutedFuture<?>, "sync stage subtype");
            check(defaultAsyncStage instanceof RoutedFuture<?>, "default async stage subtype");
            check(explicitAsyncStage instanceof RoutedFuture<?>, "explicit async stage subtype");
            check(intermediate instanceof RoutedFuture<?>, "intermediate stage subtype");
            check(chainedAsyncStage instanceof RoutedFuture<?>, "chained stage subtype");

            source.complete(7);

            check("sync-7".equals(syncStage.join()), "sync result");
            check("async-7".equals(defaultAsyncStage.join()), "default async result");
            check("explicit-7".equals(explicitAsyncStage.join()), "explicit async result");
            check("chain-16".equals(chainedAsyncStage.join()), "chained async result");

            check("main".equals(syncThread.get()), "synchronous callback thread");
            check("routed-default".equals(defaultAsyncThread.get()), "default executor routing");
            check("routed-explicit".equals(explicitAsyncThread.get()), "explicit executor routing");
            check("routed-default".equals(chainedAsyncThread.get()), "chained default executor routing");

            System.out.println("dependent stages preserve subclass: true");
            System.out.println("sync callback thread: " + syncThread.get());
            System.out.println("default async callback thread: " + defaultAsyncThread.get());
            System.out.println("explicit async callback thread: " + explicitAsyncThread.get());
            System.out.println("chained default async callback thread: " + chainedAsyncThread.get());
            System.out.println("all stage results: sync-7, async-7, explicit-7, chain-16");
        } finally {
            defaultPool.shutdownNow();
            explicitPool.shutdownNow();
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static final class RoutedFuture<T> extends CompletableFuture<T> {
        private final Executor executor;

        RoutedFuture(Executor executor) {
            this.executor = executor;
        }

        @Override
        public <U> CompletableFuture<U> newIncompleteFuture() {
            return new RoutedFuture<>(executor);
        }

        @Override
        public Executor defaultExecutor() {
            return executor;
        }
    }
}
```

Save as `Main.java`, compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
dependent stages preserve subclass: true
sync callback thread: main
default async callback thread: routed-default
explicit async callback thread: routed-explicit
chained default async callback thread: routed-default
all stage results: sync-7, async-7, explicit-7, chain-16
```

In this program, `source.complete(7)` is called on the `main` thread, so the synchronous callback observes that thread. The async callback without an explicit executor runs on `routed-default`; the async callback with an explicit executor runs on `routed-explicit`. This thread observation belongs to this test program with two explicitly named single-thread executors, not a guarantee that every synchronous callback in every application always runs on the thread calling `complete`.

## 7. What the Two Hooks Do Not Change

### Synchronous methods do not use `defaultExecutor()`

`thenApply`, `thenAccept`, `thenRun`, `thenCompose`, `handle`, and `whenComplete` do not become async simply because a subclass overrides `defaultExecutor()`. If you need to offload work from the stage-completing thread, call the `...Async` variant.

### Explicitly passed executors take precedence

For example, `thenApplyAsync(action, executor)` uses the executor in the parameter. Overriding `defaultExecutor()` does not override that choice. That allows a chain to have a default executor while specific steps use a specialized executor.

### Static factories do not pick up hooks from a subclass instance

Static factories such as `CompletableFuture.supplyAsync(...)` and `CompletableFuture.runAsync(...)` are not called on a subclass instance, so they do not use a specific object's `defaultExecutor()` or `newIncompleteFuture()` override. If you need executor control for static factories, pass an executor via the corresponding overload; if you need a root future of the subclass type, construct the subclass instance according to the application's design.

### They do not manage executor lifecycle on behalf of the caller

`defaultExecutor()` returns the executor used to run tasks; it does not make `CompletableFuture` own or automatically shut down that executor. The executor's owner must decide when to shut down, await termination, and handle rejected tasks.

## 8. Safe Subclass Design

- **Keep configuration stable:** store the executor in a `final` field and pass the same configuration to new dependent stages.
- **Return a new object:** each `newIncompleteFuture()` call should create a fresh incomplete future dedicated to the new stage.
- **Do not create pools inside the hook:** the hook may be called frequently when building stage chains; creating a pool each time will leak threads and resources.
- **Do not shut down the executor inside `newIncompleteFuture()` or `defaultExecutor()`:** multiple stages may still be sharing the executor.
- **Choose an appropriate pool:** CPU-bound and blocking I/O tasks have different characteristics. Use a dedicated executor when you need load isolation or to avoid stalling the common pool.
- **Bound resources:** thread pools, queues, and rejection policies must fit the workload. `CompletableFuture` does not provide automatic backpressure for an unbounded task producer.
- **Handle rejection:** if an executor rejects a task, the async stage may complete exceptionally. Handle errors with `exceptionally`, `handle`, or the application's error-reporting mechanism.
- **Do not rely on synchronous callback ordering:** when multiple completions depend on one another, execution order can depend on completion state and the triggering thread. Use stage relationships alone to express required business ordering.

## 9. When Should You Override?

| Need | Approach |
| --- | --- |
| Want dependent stages to remain the subclass | Override `newIncompleteFuture()` |
| Want async methods without an executor argument to use a custom pool | Override `defaultExecutor()` |
| Want both stage type and executor preserved throughout the chain | Override both |
| Only one task needs a special executor | Use the async overload with an executor parameter |
| Only need an ordinary future chain | Use base `CompletableFuture`; no subclass needed |

There is no need to create a subclass just to switch the executor for a single operation; an overload with an explicit executor is usually easier to read. Subclassing is useful when it establishes a consistent default policy across many stages or when stages need to carry a custom implementation or configuration.

## 10. Common Mistakes

1. **Overriding only `defaultExecutor()`.** The first async callback may run on the right pool, yet the dependent future can still be a base `CompletableFuture`; later stages lose the subclass policy.
2. **Overriding only `newIncompleteFuture()`.** The subclass type is preserved, but async methods without an executor argument still use the base class's default executor.
3. **Returning `this` from `newIncompleteFuture()`.** Multiple stages will share a single future, breaking the independent completion model.
4. **Returning an already completed future.** A dependent stage needs a new future in the incomplete state so completion logic can attach the result.
5. **Creating a new executor on every hook call.** Each stage can spawn another thread pool; executor configuration should be created and managed at the application or owning-object level.
6. **Thinking `defaultExecutor()` affects `thenApply`.** Only async methods without an executor argument use this hook.
7. **Thinking the default executor overrides an explicit executor.** Overloads taking an executor always use the passed executor.
8. **Thinking static `supplyAsync` uses the subclass configuration.** Static factories do not run on a subclass instance; pass the executor explicitly or construct the root subclass yourself.
9. **Shutting down the pool too early.** If the executor is shut down while dependent stages still need to be scheduled, tasks can be rejected.
10. **Relying on thread names to define business correctness.** Thread names are only useful for observation and routing tests; verify results and stage relationships with `join`, `get`, or proper composition.

## 11. Takeaways

1. `newIncompleteFuture()` was added in Java 9 and creates an incomplete future for dependent stages.
2. Override `newIncompleteFuture()` so new stages keep using the subclass and retain required configuration.
3. `defaultExecutor()` was added in Java 9 and returns the default executor for async methods without an explicit executor.
4. Synchronous methods do not use `defaultExecutor()`; async overloads with an explicit executor use the passed executor.
5. To preserve both subclass type and default executor across a chain, you usually need to override both hooks.
6. Every dependent stage needs a new future; never return `this` or a shared future.
7. The application owner manages the executor lifecycle; the subclass only supplies the executor for async operations.
8. Separately test stage types, execution threads, explicit executors, and multi-step stage chains.