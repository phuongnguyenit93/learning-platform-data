# CompletableFuture: thenApply, thenCompose, and Combining Independent Results

Suppose a screen needs to display **customer details**, **product details**, and **shipping fee**. Customer and product details can be fetched independently, yet calculating the shipping fee requires both the customer's address and the product's attributes. If every step is written as a thread-blocking sequence, the application both struggles to express dependencies and misses out on executing independent work concurrently.

In Java, `CompletableFuture<T>` represents a value of type `T` **that may only become ready in the future**, while allowing subsequent processing stages to be wired without calling `get()` or `join()` at each step. Three core operations are:

- **`thenApply`:** given `T`, apply `T → R` to produce `R`; the result is `CompletableFuture<R>`.
- **`thenCompose`:** given `T`, apply `T → CompletionStage<R>` to continue an async task with a **data dependency**; the result stays flattened as `CompletableFuture<R>`, avoiding two nested layers.
- **`thenCombine`:** when **two independent tasks** both complete normally, apply `(A, B) → R` to combine both values into one result.

```text
Data dependency:
  Future<A> --thenApply(A -> B)--> Future<B>
  Future<A> --thenCompose(A -> Future<B>)--> Future<B>

Two independent sources:
  Future<A> -------+
                   +-- thenCombine((A, B) -> R) --> Future<R>
  Future<B> -------+
```

These are operations for **composing asynchronous workflows**. They express **when a stage may use data**, rather than automatically guaranteeing each stage runs on a separate thread, that all I/O is non-blocking, or that callbacks are pure.

Within the **FUNCTIONAL_PROGRAMMING** module, this lesson belongs to the **Concurrency and Parallelism** chapter. We connect Java syntax with **higher-order functions, composition, pure functions, immutable data, side-effect management**, and performance trade-offs when tasks overlap. Examples use **Java 17**; code with a `main` class is standalone, while short snippets are explained in context of declared types.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `T`, `Future<T>`, `CompletionStage<T>`, and `CompletableFuture<T>`; describe normal vs. exceptional completion.
2. Read and write `thenApply` as mapping one value to another, knowing callbacks run only on the success path.
3. Use `thenCompose` when a step needs a prior result to **decide or start** the next async task, avoiding `CompletableFuture<CompletableFuture<R>>`.
4. Use `thenCombine`, `thenAcceptBoth`, and `allOf` to coordinate **independent** tasks, understanding `allOf` does not automatically collect values into a list.
5. Separate **data dependencies** from **execution schedules and thread counts**, avoiding "fake parallelism" caused by blocking waits.
6. Understand the difference between `thenApply` and `thenApplyAsync`, choose an appropriate `Executor`, and see the effects of blocking I/O callbacks.
7. Trace how exceptions propagate through stages; use `exceptionally`, `handle`, `whenComplete`, and `orTimeout` under explicit policies.
8. Distinguish a future being canceled or timing out from the background task **actually stopping**.
9. Establish a **functional core / imperative shell** boundary in async workflows, keeping callbacks stateless when possible.
10. Test success paths, error paths, dependency order, combined outputs, and side effects using test-controlled futures.

## 1. Mental Model: A Value That Will Arrive, or a Computation That Will Fail

A variable of type `CompletableFuture<T>` **is not a `T`**. It is an object representing the outcome of a computation that may later be:

- **Completed normally** (*normal completion*) with a value `T`. In Java, a normal completion value can be `null`; enforce a non-null contract if your domain demands it.
- **Completed exceptionally** (*exceptional completion*) when a task or callback throws, or when explicitly completed exceptionally.
- **Incomplete** (*incomplete*), while dependent stages wait for completion conditions to trigger.

Canceling a future with `cancel` is also a form of **exceptional completion** under `CompletableFuture`'s contract, not a separate kind of successful result.

```text
             CompletableFuture<T>
                       |
               completed yet?
                 /          \
               no           yes
               |            |
           pending      normal / exceptional
                           |         |
                           T       Throwable
```

`CompletionStage<T>` is the **interface** describing dependent stages, while `CompletableFuture<T>` is the **implementation class** implementing both `Future<T>` and `CompletionStage<T>` with completion and observation methods. Most examples use `CompletableFuture` for brevity, yet services can expose `CompletionStage<T>` when wanting to withhold completion control from callers.

### 1.1. An Already-Completed Future

```java
import java.util.concurrent.CompletableFuture;

class AlreadyCompleted {
    public static void main(String[] args) {
        CompletableFuture<Integer> ready =
            CompletableFuture.completedFuture(21);

        CompletableFuture<Integer> doubled =
            ready.thenApply(value -> value * 2);

        System.out.println(doubled.join()); // 42
    }
}
```

`completedFuture(21)` creates an already normally completed future. `thenApply` returns a **new future** for the transformed stage rather than mutating `21` into `42`. This example **does not prove multiple threads are involved**: the callback can execute directly on the calling thread since the prior stage is already done.

### 1.2. Completing From an Asynchronous Operation

```java
import java.util.concurrent.CompletableFuture;

class DeferredValue {
    public static void main(String[] args) {
        CompletableFuture<String> task =
            CompletableFuture.supplyAsync(() -> "java");

        CompletableFuture<String> upper =
            task.thenApply(String::toUpperCase);

        System.out.println(upper.join()); // JAVA
    }
}
```

`supplyAsync` submits work to a default executor when none is supplied. `join()` at the end is a **wait boundary** so `main` can print; inside the pipeline there is no need to block to pass the `String` from one stage to the next.

A future **does not run anything by itself** unless a task completes it: `new CompletableFuture<>()` only creates a pending placeholder. Do not confuse creating a future object with launching actual work.

## 2. Starting Tasks: `supplyAsync`, `runAsync`, and `Executor`

Java provides convenient entry points:

| Method | Callback | Result | When to Use? |
| --- | --- | --- | --- |
| `supplyAsync(Supplier<T>)` | Returns a `T` | `CompletableFuture<T>` | Need a value from a task |
| `runAsync(Runnable)` | Returns nothing | `CompletableFuture<Void>` | Only need to know task finished or failed |
| `completedFuture(T)` | No new task | Completed future | Tests, caches, or precomputed values |
| `failedFuture(Throwable)` | No new task | Exceptionally completed future | Representing a known error, Java 9+ |

Example using an application-managed executor:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class ExplicitExecutor {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> value =
                CompletableFuture.supplyAsync(() -> 10, executor);

            CompletableFuture<Integer> result =
                value.thenApply(number -> number + 5);

            System.out.println(result.join()); // 15
        } finally {
            executor.shutdown();
        }
    }
}
```

`Executor` decides **where work is dispatched**, not purity. Creating a bounded thread pool like this surfaces resource policy; production apps also need appropriate worker counts, queue limits, overload protection, timeouts, and shutdown rules per workload.

**Distinguish two situations:** `supplyAsync(() -> blockingHttpCall(), executor)` lets the **initial caller thread** continue without waiting on HTTP, yet the worker thread in the executor **still blocks** until HTTP responds. For truly non-blocking transport I/O, use a client/library with an async I/O model.

### 2.1. Some Work Does Not Need Asynchrony

```java
CompletableFuture<Integer> ready =
    CompletableFuture.completedFuture(8);

CompletableFuture<Integer> result =
    ready.thenApply(number -> number * number);
```

There is no reason to push every small multiplication or string conversion onto a thread pool. For cheap callbacks, plain `thenApply` suffices; pick `thenApplyAsync` for real scheduling reasons, not just to see "Async" in method names.

## 3. `thenApply`: Transforming a Result When the Previous Stage Succeeds

Conceptual signature:

```java
// Instance method on CompletableFuture<T>:
<R> CompletableFuture<R> thenApply(
    java.util.function.Function<? super T, ? extends R> fn
);
```

If the current stage completes normally with `T`, callback `fn` runs on that value to produce `R`. If the current stage completes exceptionally, the transform callback is **not** called on the success path; the resulting stage completes exceptionally too.

\[
\mathrm{thenApply}: \mathrm{Future}(T)\times(T\to R)
\longrightarrow \mathrm{Future}(R).
\]

### 3.1. Inputs, Outputs, and Types Across Stages

```java
import java.util.concurrent.CompletableFuture;

record Customer(String id, String name) {}
record CustomerView(String label) {}

class ApplyExample {
    public static void main(String[] args) {
        CompletableFuture<Customer> customer =
            CompletableFuture.completedFuture(
                new Customer("U-1", "  An  ")
            );

        CompletableFuture<CustomerView> view =
            customer.thenApply(
                value -> new CustomerView(value.name().strip())
            );

        System.out.println(view.join());
        // CustomerView[label=An]
    }
}
```

Type progression:

```text
CompletableFuture<Customer>
       |
       | thenApply(Customer -> CustomerView)
       v
CompletableFuture<CustomerView>
       |
       | join() at main/test boundary
       v
CustomerView
```

This applies **higher-order functions**: `thenApply` accepts a function as a value. If the mapper reads only immutable `Customer` fields and builds a new `CustomerView`, the transformation itself is pure; the future merely coordinates **when** data is ready to run it.

### 3.2. Composing Multiple Pure Transformations

```java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;

class ApplyComposition {
    public static void main(String[] args) {
        Function<String, String> trim = String::strip;
        Function<String, String> upper =
            value -> value.toUpperCase(Locale.ROOT);
        Function<String, Integer> length = String::length;

        CompletableFuture<Integer> result =
            CompletableFuture.completedFuture(" java ")
                .thenApply(trim)
                .thenApply(upper)
                .thenApply(length);

        System.out.println(result.join()); // 4
    }
}
```

With side-effect-free functions, we can reason about `length(upper(trim(x)))` much like a data `map` pipeline. Yet never assume the runtime runs these three callbacks on three separate threads; these are **three sequential data dependencies**, because the second needs the first's output.

### 3.3. When a Callback Throws an Exception

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class ApplyFailure {
    public static void main(String[] args) {
        CompletableFuture<Integer> failed =
            CompletableFuture.completedFuture("not-a-number")
                .thenApply(Integer::parseInt);

        try {
            System.out.println(failed.join());
        } catch (CompletionException exception) {
            System.out.println(
                exception.getCause() instanceof NumberFormatException
            ); // true
        }
    }
}
```

`thenApply` does not catch exceptions and silently convert them into `Optional.empty()` or `0`. When the mapper throws, the dependent future completes exceptionally; callers decide whether to recover, classify, or propagate upward.

## 4. `thenApply` and `thenApplyAsync` Have Different Execution Policies

`thenApply` is a **non-async continuation**: the callback may run on the thread completing the prior stage, or on another thread invoking the completion operation, depending on state and implementation. If the future is already complete when attaching the callback, it can run immediately on the thread calling `thenApply`.

`thenApplyAsync` requests that the callback stage be **dispatched for asynchronous execution** on either the default executor or an explicit executor:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class ApplyScheduling {
    public static void main(String[] args) {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<String> ready =
                CompletableFuture.completedFuture("hello");

            CompletableFuture<String> result =
                ready.thenApplyAsync(
                    String::toUpperCase,
                    worker
                );

            System.out.println(result.join()); // HELLO
        } finally {
            worker.shutdown();
        }
    }
}
```

Consequences:

1. **`thenApply` does not spawn a new thread.** If the source is already done, it can execute inline during attachment.
2. **`thenApplyAsync` does not mean "a fresh thread every time."** It submits work to an executor, which may reuse workers.
3. If the executor rejects the task or is shut down, the stage can complete exceptionally per scheduling rules.
4. `thenApplyAsync` helps **offload heavy callbacks from I/O completion threads**, subject to executor configuration.
5. Never assume a non-async callback always runs on "the previous future's thread"; thread names observed while debugging are not a contract to rely on.

### 4.1. Do Not Use `thenApplyAsync` to Wrap Trivial Operations

```java
CompletableFuture<Integer> next = previous
    .thenApplyAsync(x -> x + 1);
```

This adds scheduling overhead compared to `thenApply(x -> x + 1)`. If `x + 1` is trivial and needs no thread isolation, dispatching it to an executor usually **yields no benefit**. Scheduling choices must rest on actual cost and resource limits.

## 5. `thenCompose`: Next Stage Needs the Previous Result to Start a New Task

Suppose we need to **find a customer**, then use `customer.id()` to query **that customer's orders**. These two reads have a **data dependency**:

```text
findCustomer(userId)
          |
          v
      Customer
          |
          v
findOrders(customer.id())
          |
          v
      List<Order>
```

Assume each lookup returns a `CompletableFuture`. Using `thenApply`:

```java
CompletableFuture<CompletableFuture<java.util.List<Order>>> nested =
    findCustomer(userId).thenApply(
        customer -> findOrders(customer.id())
    );
```

This is an **in-context illustration**: `findCustomer`, `findOrders`, and `Order` are application-defined. Because the mapper returns `CompletableFuture<List<Order>>`, `thenApply` wraps a future **inside** a new future. To get a single future representing the final result, use `thenCompose`:

```java
CompletableFuture<java.util.List<Order>> flat =
    findCustomer(userId).thenCompose(
        customer -> findOrders(customer.id())
    );
```

Conceptual signature:

```java
// Instance method on CompletableFuture<T>:
<R> CompletableFuture<R> thenCompose(
    java.util.function.Function<
        ? super T,
        ? extends java.util.concurrent.CompletionStage<R>
    > fn
);
```

\[
\mathrm{thenCompose}: \mathrm{Future}(T)
\times (T\to\mathrm{Future}(R))
\longrightarrow\mathrm{Future}(R).
\]

`thenCompose` does not deliver `R` the moment `findCustomer` finishes. It produces a stage that **waits for the inner Future-returning task** to finish too. This chains dependent tasks without calling `join()` inside callbacks.

### 5.1. Complete Java Example Without External Services

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record User(String id, String name) {}
record Purchase(String userId, String sku) {}

final class UserPurchaseGateway {
    private final ExecutorService executor;

    UserPurchaseGateway(ExecutorService executor) {
        this.executor = executor;
    }

    CompletableFuture<User> findUser(String id) {
        return CompletableFuture.supplyAsync(
            () -> new User(id, "An"),
            executor
        );
    }

    CompletableFuture<List<Purchase>> findPurchases(String userId) {
        return CompletableFuture.supplyAsync(
            () -> List.of(
                new Purchase(userId, "BOOK"),
                new Purchase(userId, "PEN")
            ),
            executor
        );
    }
}

class ComposeExample {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            UserPurchaseGateway gateway = new UserPurchaseGateway(executor);

            CompletableFuture<List<Purchase>> purchases =
                gateway.findUser("U-1").thenCompose(
                    user -> gateway.findPurchases(user.id())
                );

            System.out.println(purchases.join().size()); // 2
        } finally {
            executor.shutdown();
        }
    }
}
```

Both `supplyAsync` calls here use **in-memory simulated data** to focus on the API. In a real app, `findUser` might complete exceptionally if the user is missing or the backend errors; choose the right contract, e.g., `CompletableFuture<Optional<User>>` when "not found" is a normal outcome.

### 5.2. Why Not Call `join()` Inside `thenApply`?

Anti-pattern:

```java
// Do not block a worker thread just to unwrap a child future:
// CompletableFuture<List<Purchase>> result =
//     gateway.findUser("U-1").thenApply(
//         user -> gateway.findPurchases(user.id()).join()
//     );
```

This version **blocks the thread running the callback** until the subtask returns. On small executors, if subtasks also need that exact blocked executor, worker starvation, reduced throughput, or deadlock can arise from scheduling/resource exhaustion. `thenCompose` declares the dependency so the runtime links completions without blocking a worker on another future.

### 5.3. `thenComposeAsync` Also Takes an Executor

`thenComposeAsync(fn, executor)` specifies where to **dispatch the callback creating the next stage**. It does not dictate which executor tasks created *inside* `fn` use; if `fn` calls an async API with its own executor, that task obeys that API's executor and contract.

**Reading tip:** if the callback returns a **plain value**, think `thenApply`; if it returns **another CompletionStage to await**, think `thenCompose`.

## 6. Type Comparison: `thenApply` vs. `thenCompose`

| Criterion | `thenApply` | `thenCompose` |
| --- | --- | --- |
| Input function | `T → R` | `T → CompletionStage<R>` |
| Result | `CompletableFuture<R>` | `CompletableFuture<R>` |
| If callback returns a future | Nested future | Flattened/chained future |
| Data relationship | Transform an available result | Start/chain task needing an available result |
| Example | `Customer → CustomerView` | `Customer → findOrders(customer.id())` |
| Functional programming link | `map` | `flatMap`/`bind` |

### 6.1. Not Every Second API Call Needs `thenCompose`

If the second API's call **does not need** the first API's result and can start independently, placing it after `thenCompose` introduces an **artificial dependency**:

```java
// API B does not depend on A, yet is needlessly delayed:
// futureA.thenCompose(a -> startIndependentB());
```

When A and B are truly independent, **start both** and use `thenCombine`. That matters far more than shaving off a few lines of code.

### 6.2. Distinguish "Nested Future" From "Nested Optional"

`thenCompose` chains async stages, conceptually like `Optional.flatMap` or `Stream.flatMap`. Yet `CompletableFuture` involves **timing, errors, scheduling, and side effects**, so never blindly apply every refactoring law of pure structures while ignoring task start order and I/O counts.

## 7. Two Independent Tasks: Start Both, Then `thenCombine`

Suppose a product page concurrently needs:

- `loadName(sku)`: fetches product name.
- `loadPrice(sku)`: fetches product price.

Both only need `sku`, known upfront. Do not wait for the product name to return before fetching price.

```text
                  sku
                 /   \
                v     v
         loadName    loadPrice
              |        |
       Future<Name>  Future<Price>
              |        |
              +---+----+
                  |
           thenCombine(name,price)
                  |
                  v
          Future<ProductView>
```

`thenCombine` takes another future and a `BiFunction<A,B,R>`. When **both complete normally**, the callback creates the combined value:

```java
// Conceptual signature on CompletableFuture<T>:
<U, V> CompletableFuture<V> thenCombine(
    java.util.concurrent.CompletionStage<? extends U> other,
    java.util.function.BiFunction<? super T, ? super U, ? extends V> fn
);
```

### 7.1. Standalone Java 17 Example

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record ProductView(String name, long cents) {}

class CombineIndependent {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> name =
                CompletableFuture.supplyAsync(() -> "Notebook", executor);

            CompletableFuture<Long> price =
                CompletableFuture.supplyAsync(() -> 12_500L, executor);

            CompletableFuture<ProductView> result =
                name.thenCombine(
                    price,
                    ProductView::new
                );

            System.out.println(result.join());
            // ProductView[name=Notebook, cents=12500]
        } finally {
            executor.shutdown();
        }
    }
}
```

**Both tasks are started before** `thenCombine` is attached. They **can overlap** if the executor and environment allow, though the example does not promise the OS runs them on two CPU cores at the exact same instant.

### 7.2. What If the Two Sources Are Not Actually Independent?

If reading price requires a `productId` only discovered after finding a name or product, then `loadPrice(product.id())` has a data dependency on the earlier step and needs `thenCompose`. Do not force `thenCombine` by passing fake IDs or reading shared mutable state to bypass the signature.

### 7.3. When You Only Need to Know Both Finished Without a Combined Value

`thenAcceptBoth` accepts two values and a `BiConsumer<A,B>`, returning `CompletableFuture<Void>`; `runAfterBoth` runs a `Runnable` once both complete normally without consuming values. These fit **effect boundaries**, whereas if you want a result value for further pure composition, `thenCombine` is clearer.

**Do not use `thenAcceptBoth` to mutate a shared `ArrayList` as a way to collect values**; produce values via functions, then run external effects at a step with explicit policies.

## 8. Does `thenCombine` Make Callbacks Run in Parallel?

No. It is a **join point** in the dependency graph: the combining callback **can only use A and B after both stages succeed**. Whether tasks A and B overlap in time depends on **how they were started and where they execute**.

Example with an artificial dependency:

```java
// B only starts after A finishes normally:
// CompletableFuture<B> b =
//     a.thenCompose(valueOfA -> startB());
//
// a.thenCombine(b, (valueOfA, valueOfB) -> ...);
```

`thenCombine` here **cannot recover lost overlap time**. By contrast:

```java
// Both have their inputs upfront:
// CompletableFuture<A> a = startA();
// CompletableFuture<B> b = startB();
// CompletableFuture<R> r = a.thenCombine(b, this::combine);
```

This is the **data-independent** pattern. If an external I/O resource caps concurrent requests or the executor is tiny, rate limits and backpressure are still needed in orchestration.

### 8.1. Data Independence Differs From Side-Effect Independence

Two tasks passing no data to each other are **not automatically safe to overlap**:

- Both write to the same database record.
- Both mutate an unsynchronized `HashMap`.
- Task A deletes a file task B is reading.
- Both share a client/transaction disallowing concurrent calls.

Before starting tasks concurrently, check **both data dependencies and effect dependencies**. Functional thinking favors immutable inputs and side-effect-free transforms to make independence easier to verify, yet a `CompletableFuture` pipeline alone does not prove two tasks will not contend on resources.

## 9. From Two Sources to Many Sources: `CompletableFuture.allOf`

`thenCombine` is handy for combining **two** values. When collecting results from a list of independent tasks, Java provides `CompletableFuture.allOf(...)`.

`allOf` accepts multiple `CompletableFuture<?>` and returns **`CompletableFuture<Void>`**. The resulting stage completes when **all passed futures complete**; if any completes exceptionally, `allOf` completes exceptionally too. It is an **"all done" signal**, not a list collector returning `List<T>`.

### 9.1. Example Gathering Multiple Numbers

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

class AllOfExample {
    public static void main(String[] args) {
        List<CompletableFuture<Integer>> tasks = List.of(
            CompletableFuture.completedFuture(2),
            CompletableFuture.completedFuture(3),
            CompletableFuture.completedFuture(5)
        );

        CompletableFuture<?>[] array =
            tasks.toArray(CompletableFuture[]::new);

        CompletableFuture<List<Integer>> values =
            CompletableFuture.allOf(array)
                .thenApply(ignored -> tasks.stream()
                    .map(CompletableFuture::join)
                    .toList()
                );

        System.out.println(values.join()); // [2, 3, 5]
    }
}
```

Why is `join()` inside this mapper acceptable when we warn **not to block inside continuations**?

- `thenApply` runs only on **`allOf`'s success path**.
- Once `allOf` completes normally, **every component future has already completed normally**; calling `join()` on each returns its value immediately without waiting on incomplete work.
- If any component future failed, `allOf` completes exceptionally and the downstream mapper **does not run on the success path**; `values` also completes exceptionally.

This is **unwrapping already-completed results**, unlike calling `findOrders(...).join()` inside a callback waiting on a newly launched task.

### 9.2. Do Not Call `join` to Build the List *Before* `allOf` Completes

Anti-pattern:

```java
// Immediately blocks the calling thread:
// List<Integer> values = tasks.stream()
//     .map(CompletableFuture::join)
//     .toList();
```

This may still yield results, yet it **turns waiting into thread blocking** and loses non-blocking graph composition. To keep downstream stages asynchronous, build `allOf(...).thenApply(...)`.

### 9.3. `allOf` With an Empty Set

```java
CompletableFuture<Void> noTasks =
    CompletableFuture.allOf();

System.out.println(noTasks.isDone()); // true
```

With **zero futures**, `allOf()` returns an already normally completed stage. This helps when task counts come from a potentially empty list. Still, do not confuse "no work" with "source loading failed leaving no tasks": list-loading errors must be represented separately.

### 9.4. Result Order Is Chosen by the Author

`allOf` **does not guarantee** tasks finish in list order. The collector above iterates `tasks` in `List` order, yielding `[2,3,5]` in **task-list order**, not completion order.

If business logic needs priority or ID order, **attach identity to each future** via records or maps with clear contracts. Never rely on thread log order to map outputs back to tasks.

## 10. Writing a `sequence` Helper for Homogeneous Future Lists

Turning `List<CompletableFuture<T>>` into `CompletableFuture<List<T>>` is commonly called **sequence/traverse** in functional programming:

\[
\mathrm{sequence}: \mathrm{List}(\mathrm{Future}(T))
\longrightarrow \mathrm{Future}(\mathrm{List}(T)).
\]

In Java:

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

final class Futures {
    private Futures() {}

    static <T> CompletableFuture<List<T>> sequence(
        List<CompletableFuture<T>> futures
    ) {
        Objects.requireNonNull(futures, "futures");
        List<CompletableFuture<T>> tasks = List.copyOf(futures);

        CompletableFuture<?>[] all =
            tasks.toArray(CompletableFuture[]::new);

        return CompletableFuture.allOf(all)
            .thenApply(ignored -> tasks.stream()
                .map(CompletableFuture::join)
                .toList()
            );
    }
}
```

This helper handles **already-created futures of the same type `T`**. It does not start, throttle, or retry tasks. `List.copyOf` fixes the list of future references during the wait without making the inner futures immutable; each future can still complete normally or exceptionally. Typing it `List<CompletableFuture<T>>` keeps types clean without unsafe casts.

**API design:** a helper for **homogeneous `T`** is easy to read and test. When sources A, B, and C have different types, nested `thenCombine`, an aggregate record, or named combinators express intent better than casting values to `Object`.

### 10.1. What If One of the Futures Fails?

`sequence` above enforces **return the list only if all succeed**. If one fails, the combined stage fails; it does **not** silently drop failed items. If the app needs per-item successes and failures, represent each outcome as data (e.g., a sealed `Result`) and compose futures that **always complete normally with `Result`**.

**Never catch `RuntimeException` and return `List.of()`** just to "match the return type": an empty list means zero items, not system failure.

## 11. `allOf`, `anyOf`, and `applyToEither` Mean Different Things

Three commonly confused APIs:

| API | Waits For What? | Result | Use Case |
| --- | --- | --- | --- |
| `allOf(a,b,...)` | **All** futures complete | `CompletableFuture<Void>` | Synchronizing multiple results |
| `anyOf(a,b,...)` | **Any one** future completes, even exceptionally | `CompletableFuture<Object>` | Completion race; needs type and error handling |
| `a.applyToEither(b, fn)` | Either future **completing normally** to run function | `CompletableFuture<R>` | Transforming value from whichever source succeeds appropriately |

### 11.1. `anyOf` Can Fail Early

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class AnyOfExample {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
            CompletableFuture.failedFuture(
                new IllegalStateException("source unavailable")
            );
        CompletableFuture<String> slower =
            new CompletableFuture<>();

        CompletableFuture<Object> first =
            CompletableFuture.anyOf(failed, slower);

        try {
            first.join();
        } catch (CompletionException exception) {
            System.out.println(
                exception.getCause() instanceof IllegalStateException
            ); // true
        }

        slower.complete("later");
        // Late completion does not change the already-completed anyOf future.
    }
}
```

`anyOf` completes exceptionally if the **first task to finish** fails; it has no built-in "ignore errors and pick the first success" policy. If business logic wants "first successful source," design that policy explicitly, including handling **both failing** and **still-running losing tasks**.

### 11.2. `applyToEither` Is Not a Fallback for an Empty Primary

```java
import java.util.concurrent.CompletableFuture;

class EitherExample {
    public static void main(String[] args) {
        CompletableFuture<String> a =
            CompletableFuture.completedFuture("A");
        CompletableFuture<String> b =
            new CompletableFuture<>();

        CompletableFuture<Integer> length =
            a.applyToEither(b, String::length);

        System.out.println(length.join()); // 1
    }
}
```

`applyToEither` models **two racing sources offering a valid typed value**. If the value is `Optional.empty()`, that is still a **normal completion**; the API does not treat empty as "not found" and wait for the other future.

If you need "try source B only when A returns Optional.empty," use `thenCompose` on `CompletableFuture<Optional<T>>` and branch on the result rather than abusing `anyOf`/`applyToEither`.

### 11.3. Remaining Tasks Do Not Stop Automatically

Once `anyOf` or one branch of `applyToEither` finishes, other source tasks may **still be running**. Do not assume the runtime cancels HTTP requests, rolls back databases, or releases remaining resources. Design cancellation and cleanup around your I/O library/adapter capabilities.

## 12. Error Propagation Through `thenApply`, `thenCompose`, and `thenCombine`

The primary methods studied here are **success-path continuations**:

- `thenApply(fn)` transforms only if the source stage completes normally.
- `thenCompose(fn)` calls `fn` to build the child stage only if the source succeeds.
- `thenCombine(other, fn)` calls `fn` only if **both stages** complete normally.

If a source fails, dependent stages complete exceptionally; there is no `T` to pass to success callbacks. If a callback itself throws, the stage it produces completes exceptionally too.

```java
import java.util.concurrent.CompletableFuture;

class FailurePropagation {
    public static void main(String[] args) {
        CompletableFuture<Integer> source =
            CompletableFuture.failedFuture(
                new IllegalArgumentException("bad source")
            );

        CompletableFuture<Integer> mapped =
            source.thenApply(value -> value * 2);

        CompletableFuture<Integer> chained =
            mapped.thenCompose(value ->
                CompletableFuture.completedFuture(value + 1)
            );

        System.out.println(mapped.isCompletedExceptionally());  // true
        System.out.println(chained.isCompletedExceptionally()); // true
    }
}
```

The success path `value -> value * 2` does not run because `source` failed. Downstream `thenCompose` likewise receives no value to process.

### 12.1. `join()` and `get()` Differ in Exception Types

| Method | When Incomplete | When Completed Exceptionally | Usage |
| --- | --- | --- | --- |
| `join()` | **Blocks** calling thread | Usually throws `CompletionException` wrapping cause; cancellation may throw `CancellationException` | Main/test boundaries or where blocking is allowed |
| `get()` | **Blocks** calling thread | `ExecutionException` wrapping cause; cancellation throws `CancellationException` | `Future` API, with checked `InterruptedException`/`ExecutionException` |
| `get(timeout, unit)` | Blocks up to timeout | Can throw `TimeoutException` if still incomplete, plus checked exceptions | Synchronous boundaries with deadlines |

`join` omits checked `InterruptedException` from its signature; that **does not make waiting non-blocking**. In web/server apps, avoid calling `join` between async stages when `thenCompose` or `thenCombine` can compose them.

### 12.2. `CompletionException` Is Not the Root Cause

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class InspectCause {
    public static void main(String[] args) {
        CompletableFuture<Integer> failed =
            CompletableFuture.completedFuture("x")
                .thenApply(Integer::parseInt);

        try {
            failed.join();
        } catch (CompletionException wrapper) {
            Throwable cause = wrapper.getCause();
            System.out.println(cause.getClass().getSimpleName());
            // NumberFormatException
        }
    }
}
```

Do not inspect `CompletionException.toString()` strings to classify business errors. Use **root exception types or structured error types**, preserving stack traces and causes across boundaries.

## 13. `exceptionally`, `handle`, and `whenComplete`: Three Recovery Semantics

### 13.1. `exceptionally`: Recover Failure Into a `T`

```java
import java.util.concurrent.CompletableFuture;

class ExceptionallyExample {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
            CompletableFuture.failedFuture(
                new IllegalStateException("temporary outage")
            );

        CompletableFuture<String> recovered =
            failed.exceptionally(error -> "cached-value");

        System.out.println(recovered.join()); // cached-value
    }
}
```

`exceptionally` invokes its callback only when the source fails, producing a **fallback value of the same type `T`**. This is a business policy, not something to apply blindly to every error. Never turn a payment error into "paid," or an auth error into default access.

### 13.2. `handle`: Handle Both Success and Failure

```java
import java.util.concurrent.CompletableFuture;

record ReadOutcome<T>(T value, String errorCode) {}

class HandleExample {
    static CompletableFuture<ReadOutcome<Integer>> classify(
        CompletableFuture<Integer> source
    ) {
        return source.handle((value, error) ->
            error == null
                ? new ReadOutcome<>(value, null)
                : new ReadOutcome<>(null, "READ_FAILED")
        );
    }

    public static void main(String[] args) {
        var valid = classify(
            CompletableFuture.completedFuture(42)
        );
        var invalid = classify(
            CompletableFuture.failedFuture(
                new IllegalStateException("offline")
            )
        );

        System.out.println(valid.join().value());       // 42
        System.out.println(invalid.join().errorCode()); // READ_FAILED
    }
}
```

`handle` receives **value or exception** (normally only one is non-null matching completion status) and returns a **new value `R`**. `ReadOutcome` here is minimal; real domains should use clear error types and avoid arbitrary `null`s where strict correctness is needed. A sealed `Success/Failure` interface avoids contradictory states like "both value and error."

### 13.3. `whenComplete`: Observe Outcome Without Altering Normal Results

```java
import java.util.concurrent.CompletableFuture;

class WhenCompleteExample {
    public static void main(String[] args) {
        CompletableFuture<Integer> task =
            CompletableFuture.completedFuture(10);

        CompletableFuture<Integer> observed =
            task.whenComplete((value, error) -> {
                System.out.println(
                    error == null ? "ok: " + value : "failed"
                );
            });

        System.out.println(observed.join()); // 10
    }
}
```

`whenComplete` suits boundary logging/metrics because it receives both value and error without **intentionally replacing the result**. Still, the action inside `whenComplete` itself can throw, causing the dependent stage to complete exceptionally. If the source already failed, the source error takes precedence per contract; **do not use `whenComplete` as error recovery**.

| Method | When Does It Run? | Produces Replacement Result? |
| --- | --- | --- |
| `exceptionally(fn)` | Source fails | Yes, returns fallback `T` |
| `handle(fn)` | Succeeds **or** fails | Yes, can transform to `R` |
| `whenComplete(action)` | Succeeds **or** fails | Primarily observation; do not use instead of `handle` for mapping |

### 13.4. `exceptionallyCompose`: Recover With Another Async Task

Java 12+ offers `exceptionallyCompose` to **chain a CompletionStage-returning recovery**, analogous to `thenCompose` on the **error path**:

```java
import java.util.concurrent.CompletableFuture;

class RecoverAsync {
    static CompletableFuture<String> readPrimary() {
        return CompletableFuture.failedFuture(
            new IllegalStateException("primary unavailable")
        );
    }

    static CompletableFuture<String> readBackup() {
        return CompletableFuture.completedFuture("backup");
    }

    public static void main(String[] args) {
        CompletableFuture<String> resolved =
            readPrimary().exceptionallyCompose(
                error -> readBackup()
            );

        System.out.println(resolved.join()); // backup
    }
}
```

Yet this is **recovering from failure**, distinct from trying source B when source A **succeeded with empty**. Do not share one fallback logic across `Optional.empty()`, timeouts, authorization errors, and bad data when their policies differ.

## 14. Timeouts and Cancellation: Stopping Waiting vs. Stopping Work

Java 9+ provides:

- `orTimeout(duration, unit)`: if incomplete upon expiration, completes it **exceptionally with `TimeoutException`**.
- `completeOnTimeout(value, duration, unit)`: if incomplete upon expiration, **completes normally** with fallback `value`.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

class TimeoutExample {
    static CompletableFuture<String> makePending() {
        return new CompletableFuture<>();
    }

    public static void main(String[] args) {
        CompletableFuture<String> required =
            makePending().orTimeout(100, TimeUnit.MILLISECONDS);

        CompletableFuture<String> optional =
            makePending().completeOnTimeout(
                "cached", 100, TimeUnit.MILLISECONDS
            );

        // At another boundary, required.join() fails on timeout.
        // optional.join() receives "cached" if no value arrives in time.
    }
}
```

This snippet illustrates the API; **never use `Thread.sleep` to "guarantee" ordering**. In tests, control completion or time directly to avoid flaky tests.

**Importantly:** `orTimeout` and `completeOnTimeout` **mutate the completion state of the target `CompletableFuture` itself** and return that same object. If the future is shared across multiple consumers, one consumer's timeout/fallback affects **all parties using that same future**, not just that one branch. To enforce independent per-request deadlines, wrap with separate stage/cancellation mechanisms rather than mutating a shared future carelessly.

### 14.1. Completing the Future Does Not Force Background I/O to Stop

An HTTP request or blocking task already submitted to an executor may **keep running** even after its future times out. `CompletableFuture.cancel(true)` merely transitions the future to canceled state; `mayInterruptIfRunning` has no interrupt-control effect in `CompletableFuture` per JDK contract.

Therefore, distinguish:

```text
Has the future timed out / canceled?   Possibly yes.
Has the I/O task actually stopped?     Not necessarily.
Are connections/files/tx released?     Needs dedicated policy.
Could side-effecting work still run?   Yes, still possible.
```

In production, configure **timeouts directly on HTTP/database clients**, client cancellation hooks, concurrency caps, and resource cleanup to govern real lifecycles. Future-level timeouts mainly cap **how long pipelines wait for results**.

### 14.2. When Is `completeOnTimeout` Dangerous?

When fetching **signing keys, access permissions, checkout prices, or inventory**, returning a default value upon slow responses can be catastrophic. A slow response does not mean data does not exist. Only use fallbacks when **business logic allows degraded mode** and clearly distinguishes/tracks stale data.

## 15. Concurrency, Parallelism, and Asynchrony: Not Synonyms

| Concept | Focus | Example With `CompletableFuture` |
| --- | --- | --- |
| **Asynchrony** | Caller need not wait immediately at launch time | `supplyAsync` returns a future to handle later |
| **Concurrency** | Multiple tasks organized/progressing over the same span | Two independent tasks interleave while waiting on I/O |
| **Parallelism** | Multiple computations genuinely executing simultaneously on distinct hardware | Two workers running CPU-bound work on separate cores when environment allows |

Example:

```java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> loadA());

CompletableFuture<String> b =
    CompletableFuture.supplyAsync(() -> loadB());

CompletableFuture<String> combined =
    a.thenCombine(b, (x, y) -> x + "-" + y);
```

This is an **in-context diagram**; `loadA` and `loadB` are app-defined functions. Both futures launch independently so they **can overlap**, though whether they truly run in parallel depends on executor, cores, and blocking behavior.

### 15.1. Do Not Predict Timings From Diagrams Alone

Conceptually, for two independent tasks taking \(t_A\) and \(t_B\):

\[
\text{approximate sequential time} \approx t_A+t_B,
\]

\[
\text{potential overlapping time} \gtrsim \max(t_A,t_B)
\]

when ignoring or accounting separately for overhead, contention, and scheduler delay. This formula is **not a millisecond guarantee**, because tasks share CPU, network, databases, thread pools, and other limits. For small workloads, parallel orchestration can be **slower** than simple sequential execution.

### 15.2. Futures Are an Orchestration Model, Not Proof of Non-Blocking

`CompletableFuture.supplyAsync(() -> blockingJdbcQuery())` still ties up a thread waiting on I/O while the query blocks. Under thousands of concurrent requests on a small pool, **saturation or queueing** can occur. Provide:

- Bounded concurrency aligned with the database connection pool.
- Client-level I/O timeouts, backpressure, and queue bounds.
- Separation of CPU-bound and blocking I/O pools if workloads demand it.
- Observability of active tasks, queue depth, errors, and tail latency.

Never hardcode a magic "optimal" number like `Runtime.getRuntime().availableProcessors()` for all I/O scenarios; tune based on actual systems and benchmarks.

## 16. Mutable State and Callbacks: Bugs Can Appear in Very Short Code

`thenApply`, `thenCompose`, and `thenCombine` accept callbacks resembling familiar functional interfaces. Yet `Function`/`BiFunction` types **do not enforce callback purity**.

### 16.1. Anti-Pattern: Two Callbacks Mutating a Shared `ArrayList`

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> shared = new ArrayList<>();

CompletableFuture<Void> a =
    CompletableFuture.runAsync(() -> shared.add("A"));
CompletableFuture<Void> b =
    CompletableFuture.runAsync(() -> shared.add("B"));

CompletableFuture<Void> both =
    CompletableFuture.allOf(a, b);
```

This is an **in-context anti-pattern**. `ArrayList` is unsafe when tasks call `add` concurrently; results can lose elements or fail. Calling `allOf` afterward **does not retroactively make list writes safe**.

### 16.2. Return Separate Values, Combine When Both Complete

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

CompletableFuture<List<String>> a =
    CompletableFuture.supplyAsync(() -> List.of("A"));

CompletableFuture<List<String>> b =
    CompletableFuture.supplyAsync(() -> List.of("B"));

CompletableFuture<List<String>> joined =
    a.thenCombine(b, (left, right) -> {
        java.util.ArrayList<String> result =
            new java.util.ArrayList<>(left);
        result.addAll(right);
        return List.copyOf(result);
    });
```

Each task returns its **own value** without updating a shared accumulator. The combiner creates a fresh list. `List.copyOf` returns an unmodifiable list holding immutable `String` elements.

**Understand properly:** creating a **callback-local** mutable `ArrayList` does not violate avoiding mutable shared state. Mutation can be an internal implementation detail of a function as long as no mutable alias leaks and behavior remains pure relative to inputs.

### 16.3. Snapshots and Observation Order

If a callback reads mutable data changing outside the pipeline, identical inputs can yield varying outputs across thread schedules. For easier reasoning and testing:

1. Capture snapshots before launching stages where suitable.
2. Use records/value objects with invariants and immutable components.
3. Share mutable objects only with explicit sync contracts, ownership, and ordering.
4. Never assume a `final` field makes referenced nested objects thread-safe.
5. Keep I/O write effects in orchestration, never hidden inside a mapper named "normalize."

## 17. Integrated Java 17 Example: Independent and Dependent Tasks in One Graph

A quoting feature needs to:

1. Load customer by `customerId`.
2. Load product by `sku`.
3. Once **both customer and product** arrive, calculate shipping fee from **delivery region and SKU**.
4. Build a pure receipt/quote from collected data.

Graph:

```text
    customerId                       sku
        |                             |
        v                             v
   loadCustomer()               loadProduct()
        |                             |
   Future<Customer>             Future<Product>
        |                             |
        +------------+----------------+
                     |
                thenCombine
                     |
               CheckoutInput
                     |
                     v
          shippingFee(customer, product)
                     |
             CompletableFuture<Long>
                     |
                 thenCompose
                     |
                thenApply
                     |
                     v
             CompletableFuture<Receipt>
```

**Relationship to highlight:** loading customer and product are independent so they should **start together**; shipping fee depends on both values and **must not be launched with dummy arguments** beforehand.

### 17.1. Complete Source Code

Create `FutureCheckoutDemo.java` on Java 17:

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FutureCheckoutDemo {

    record Customer(String id, String region) {
        Customer {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
        }
    }

    record Product(String sku, long cents) {
        Product {
            Objects.requireNonNull(sku, "sku");
            if (cents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
        }
    }

    record CheckoutInput(Customer customer, Product product) {
        CheckoutInput {
            Objects.requireNonNull(customer, "customer");
            Objects.requireNonNull(product, "product");
        }
    }

    record Receipt(
        String customerId,
        String sku,
        long productCents,
        long shippingCents,
        long totalCents
    ) {}

    interface Gateway {
        CompletableFuture<Customer> loadCustomer(String id);
        CompletableFuture<Product> loadProduct(String sku);
        CompletableFuture<Long> shippingFee(CheckoutInput input);
    }

    static final class InMemoryGateway implements Gateway {
        private final ExecutorService executor;

        InMemoryGateway(ExecutorService executor) {
            this.executor = Objects.requireNonNull(executor);
        }

        @Override
        public CompletableFuture<Customer> loadCustomer(String id) {
            return CompletableFuture.supplyAsync(
                () -> new Customer(id, "VN-HCM"),
                executor
            );
        }

        @Override
        public CompletableFuture<Product> loadProduct(String sku) {
            return CompletableFuture.supplyAsync(
                () -> new Product(sku, 4_000L),
                executor
            );
        }

        @Override
        public CompletableFuture<Long> shippingFee(CheckoutInput input) {
            return CompletableFuture.supplyAsync(
                () -> input.customer().region().equals("VN-HCM")
                    ? 1_500L : 2_500L,
                executor
            );
        }
    }

    static final class CheckoutFlow {
        private final Gateway gateway;

        CheckoutFlow(Gateway gateway) {
            this.gateway = Objects.requireNonNull(gateway);
        }

        // Pure core: data already present, no Gateway or Clock calls.
        static Receipt makeReceipt(CheckoutInput input, long shipping) {
            if (shipping < 0) {
                throw new IllegalArgumentException(
                    "Negative shipping fee"
                );
            }

            long price = input.product().cents();
            return new Receipt(
                input.customer().id(),
                input.product().sku(),
                price,
                shipping,
                Math.addExact(price, shipping)
            );
        }

        // Imperative shell: wires task graph, no intermediate join.
        CompletableFuture<Receipt> quote(
            String customerId,
            String sku
        ) {
            CompletableFuture<Customer> customer =
                gateway.loadCustomer(customerId);

            CompletableFuture<Product> product =
                gateway.loadProduct(sku);

            return customer
                .thenCombine(product, CheckoutInput::new)
                .thenCompose(input ->
                    gateway.shippingFee(input)
                        .thenApply(fee -> makeReceipt(input, fee))
                );
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        try {
            Gateway gateway = new InMemoryGateway(executor);
            CheckoutFlow flow = new CheckoutFlow(gateway);

            CompletableFuture<Receipt> result =
                flow.quote("U-1", "BOOK");

            // main is allowed to wait at demo/test boundary.
            Receipt receipt = result.join();

            System.out.println(receipt);
            // Receipt[customerId=U-1, sku=BOOK,
            // productCents=4000, shippingCents=1500, totalCents=5500]
        } catch (CompletionException exception) {
            System.err.println(
                "Async operation failed: " + exception.getCause()
            );
        } finally {
            executor.shutdown();
        }
    }
}
```

The example **touches no real database or network**: `InMemoryGateway` yields deterministic values to highlight composition. A production gateway may hit external services and must publish proper error contracts, timeouts, and executor/client management.

### 17.2. Reading Types at Each Point

| Expression | Type | Why? |
| --- | --- | --- |
| `gateway.loadCustomer(...)` | `CompletableFuture<Customer>` | Does not yet wait for customer data |
| `gateway.loadProduct(...)` | `CompletableFuture<Product>` | Independent of customer |
| `customer.thenCombine(product, CheckoutInput::new)` | `CompletableFuture<CheckoutInput>` | Has both values before building input |
| `gateway.shippingFee(input)` | `CompletableFuture<Long>` | Fee requires combined input |
| `feeFuture.thenApply(fee -> makeReceipt(input,fee))` | `CompletableFuture<Receipt>` | Produces final value object |
| `combined.thenCompose(...)` | `CompletableFuture<Receipt>` | Chains fee future without nesting futures |

Replacing `thenCompose` with `thenApply` at the fee step turns the return type into **`CompletableFuture<CompletableFuture<Receipt>>`**. The compiler accepts that nested type, yet the external API becomes awkward and fails to directly represent **both fee and receipt completing**.

### 17.3. Why Is `CheckoutFlow` the Shell While `makeReceipt` Is the Core?

`CheckoutFlow.quote` **starts and coordinates** tasks via `Gateway`; call counts and timing depend on external sources. `makeReceipt` receives known `CheckoutInput` and `shipping`, validates domain bounds, and builds `Receipt` with `Math.addExact`. On immutable inputs, it is a deterministic transformation easy to unit-test without threads or futures.

**Condition for reporting success:** this example only **generates a quote**, without placing orders or charging payments. If a final step must persist an order or send email, put that effect in a dedicated shell port handling errors and idempotency; never label a `Receipt` as "paid" just because the calculation pipeline finished.

### 17.4. What If One Source Fails?

If `loadProduct` completes exceptionally, `thenCombine` does not call `CheckoutInput::new`, so `shippingFee` never starts on the success path. **However, already-started `loadCustomer` may keep running**: `thenCombine` does not cancel sibling futures when one fails. For costly I/O sources, design cancellation/timeouts at the gateway or coordinator level.

## 18. Designing Errors in Practice: Missing Data vs. System Failure

`CompletableFuture<T>` expresses **timing and success/failure of a computation**, not "query succeeded but found nothing." For lookups that may find no match, the return type should often be:

```java
java.util.concurrent.CompletableFuture<
    java.util.Optional<Customer>
> lookupCustomer(String customerId);
```

Contract assumptions:

- Normal completion with `Optional.of(customer)`: query succeeded, **data found**.
- Normal completion with `Optional.empty()`: query succeeded, **not found**.
- Exceptional completion: **query failed** (timeout, connection error, corrupted data...), cannot tell whether customer exists.

### 18.1. Fallback Branch Only When Optional Is Empty

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

class AsyncFallback {
    static CompletableFuture<Optional<String>> primary() {
        return CompletableFuture.completedFuture(Optional.empty());
    }

    static CompletableFuture<Optional<String>> backup() {
        return CompletableFuture.completedFuture(
            Optional.of("fallback")
        );
    }

    static CompletableFuture<Optional<String>> resolve() {
        return primary().thenCompose(found ->
            found.isPresent()
                ? CompletableFuture.completedFuture(found)
                : backup()
        );
    }
}
```

Note: this is a **dependency**. `backup()` runs only if `primary()` completes **normally with empty**. If primary completes exceptionally, the callback does not run and the error propagates unless a separate error-recovery policy exists.

### 18.2. Do Not Default to `exceptionally(error -> Optional.empty())`

```java
// Anti-pattern when infrastructure failure does not mean data is absent:
// CompletableFuture<Optional<Customer>> hiddenError =
//     gateway.lookupCustomer(id)
//         .exceptionally(error -> Optional.empty());
```

This turns "unknown due to source failure" into "checked and absent," potentially granting wrong permissions, using stale prices, or overwriting data. If *degraded mode* genuinely allows fallback after transient errors, **classify errors explicitly** and flag that data may be stale.

### 18.3. Combining Multiple Errors: `allOf` Does Not Accumulate All Causes

If both A and B fail, `allOf(A,B)` completes exceptionally, yet does **not collect every error from every future** for form validation or reporting. To collect individual errors:

1. Define a value type `Result<T>` with `Success`/`Failure`.
2. Use `handle` on **each future** to turn normal/exceptional completion into a **normally completed Result**.
3. Use `allOf` or `sequence` to collect `List<Result<T>>`.
4. Classify per-task errors without swallowing stack traces of critical failures.

Minimal example:

```java
import java.util.concurrent.CompletableFuture;

sealed interface Outcome<T>
    permits Outcome.Success, Outcome.Failure {
    record Success<T>(T value) implements Outcome<T> {}
    record Failure<T>(Throwable cause) implements Outcome<T> {}
}

class ObserveOutcomes {
    static <T> CompletableFuture<Outcome<T>> asOutcome(
        CompletableFuture<T> source
    ) {
        return source.handle((value, error) ->
            error == null
                ? new Outcome.Success<T>(value)
                : new Outcome.Failure<T>(error)
        );
    }
}
```

In real domains, separate **expected data errors** from **bugs/resource exhaustion**, converting only allowed errors into data rather than treating every `Throwable` as a normal business error. This pattern uses `Throwable` to demonstrate collection mechanics, not a policy of catching and ignoring everything.

## 19. Testing Async Code Without `Thread.sleep`

Tests that sleep `100ms` hoping a future finishes are **flaky**: slow machines, loaded schedulers, or varied CI environments break timing assumptions. For composition logic, create **incomplete `CompletableFuture`s** and drive order explicitly via `complete` and `completeExceptionally`.

### 19.1. Test `thenApply` Runs Only Once Data Arrives

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

class ApplyGateTest {
    public static void main(String[] args) {
        CompletableFuture<Integer> source = new CompletableFuture<>();
        AtomicInteger calls = new AtomicInteger();

        CompletableFuture<Integer> doubled =
            source.thenApply(value -> {
                calls.incrementAndGet();
                return value * 2;
            });

        if (calls.get() != 0 || doubled.isDone()) {
            throw new AssertionError("Callback ran too early");
        }

        source.complete(21);

        if (doubled.join() != 42 || calls.get() != 1) {
            throw new AssertionError("Wrong mapped result");
        }
    }
}
```

The callback uses a counter purely for **test observation**; business code should stick to pure computation where possible.

### 19.2. Test `thenCompose` Chains Two Stages Properly

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

class ComposeGateTest {
    public static void main(String[] args) {
        CompletableFuture<Integer> userId = new CompletableFuture<>();
        CompletableFuture<String> details = new CompletableFuture<>();
        AtomicInteger started = new AtomicInteger();

        CompletableFuture<String> result =
            userId.thenCompose(id -> {
                started.incrementAndGet();
                return details;
            });

        if (started.get() != 0) {
            throw new AssertionError("Dependent lookup started too early");
        }

        userId.complete(7);
        if (started.get() != 1 || result.isDone()) {
            throw new AssertionError("Should wait for dependent future");
        }

        details.complete("details-7");
        if (!"details-7".equals(result.join())) {
            throw new AssertionError("Wrong composition result");
        }
    }
}
```

This test proves two facts: the child-creating callback **only runs after the source value arrives**, and the final future **waits for the child future**. No thread pools or sleeps are needed to verify those laws.

### 19.3. Test `thenCombine` Waits for Both Sources

```java
import java.util.concurrent.CompletableFuture;

class CombineGateTest {
    public static void main(String[] args) {
        CompletableFuture<String> name = new CompletableFuture<>();
        CompletableFuture<Integer> count = new CompletableFuture<>();

        CompletableFuture<String> result =
            name.thenCombine(
                count,
                (n, c) -> n + ":" + c
            );

        name.complete("A");
        if (result.isDone()) {
            throw new AssertionError("Must wait for count");
        }

        count.complete(3);
        if (!"A:3".equals(result.join())) {
            throw new AssertionError("Wrong combined value");
        }
    }
}
```

**Note:** sequentially calling `complete` does not prove two tasks run in parallel. It proves **dependency relationships in the graph**. Performance and overlap require benchmarks/telemetry in a real execution environment.

### 19.4. Test Failure Path and Skipped Success Callbacks

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicBoolean;

class FailureGateTest {
    public static void main(String[] args) {
        CompletableFuture<Integer> source = new CompletableFuture<>();
        AtomicBoolean called = new AtomicBoolean(false);

        CompletableFuture<Integer> mapped =
            source.thenApply(value -> {
                called.set(true);
                return value + 1;
            });

        source.completeExceptionally(
            new IllegalStateException("service offline")
        );

        if (called.get()) {
            throw new AssertionError("Mapper must not run on failure");
        }

        try {
            mapped.join();
            throw new AssertionError("Expected failure");
        } catch (CompletionException expected) {
            if (!(expected.getCause() instanceof IllegalStateException)) {
                throw new AssertionError("Unexpected failure", expected);
            }
        }
    }
}
```

### 19.5. Recommended Test Matrix

| Scenario | Assertion Needed |
| --- | --- |
| Source stage succeeded | `thenApply` transforms value properly |
| Source stage incomplete | Success callback has not run yet |
| Source stage failed | `thenApply`/`thenCompose` skip success path |
| Child task in `thenCompose` pending | Final future remains incomplete |
| One source of `thenCombine` incomplete | Combiner callback has not run yet |
| Both sources of `thenCombine` succeed | Combined result is accurate |
| One source of `thenCombine` fails | No fake success output produced |
| `allOf` with empty list | Completes normally |
| `allOf` with multiple tasks | Preserves task-list order when helper chooses so |
| Callback throws exception | Dependent future fails with right cause |
| Timeout | Reports timeout per contract; does not assume underlying task stopped |
| Task cancellation | Future transitions properly; resource policy handled separately |
| Source completed before attaching callback | Right value, no assumption about which thread runs callback |
| Executor shut down/overloaded | Scheduling error classified; no silent lost results |
| Execution with mutable shared state | Concurrent protection or shared-mutation-free design |

For testing timeout policies, inject clocks/schedulers or use test tools supporting virtual time when available. Never use `Thread.sleep` as timing proof for distributed behavior.

## 20. Relationship to Functor, Monad, and Applicative: Limited Analogies

In functional programming, familiar shapes appear:

| Pattern | Java Operation | Interpretation |
| --- | --- | --- |
| **Map/Functor** | `future.thenApply(f)` | Transform a value wrapped in an async context |
| **Bind/flatMap/Monad-like** | `future.thenCompose(f)` | Chain a step creating a new async context from the old value |
| **Independent combination/Applicative-like** | `futureA.thenCombine(futureB, combine)` | Use two results without one source deciding to start the other |
| **Sequence/traverse** | `allOf(...).thenApply(...)` | Collect many results once all tasks succeed |

Ignoring timing and side effects, these resemble:

\[
\mathrm{map}\;f : F(A)\to F(B),
\]

\[
\mathrm{bind}\;f : F(A)\to (A\to F(B))\to F(B).
\]

Yet Java's `CompletableFuture` carries **non-mathematical** details: tasks can launch eagerly upon API calls, callbacks execute across threads, exceptions carry causes, and cancellation/timeouts have side effects. Therefore:

- Do not assume pure-function substitution laws preserve **I/O timing**, thread choice, or request counts.
- Do not assume an **Applicative-like shape** makes tasks run in parallel by itself; how tasks start and which executor runs them determine overlap.
- Do not assume `thenCompose` means "run everything sequentially": only **data-dependent stages** wait, while other independent tasks can still progress concurrently.
- Keep transformations **pure** and inputs **immutable** wherever possible so reasoning and refactoring stay meaningful.

### 20.1. Composition Laws From a Value Perspective

For pure functions `f: A→B` and `g: B→C`, we expect:

```java
future.thenApply(f).thenApply(g);
future.thenApply(f.andThen(g));
```

to yield the **same value** on the success path. Still, they can differ in stage counts, callback scheduling, exception points, and side-effect observation timing if `f`/`g` are impure. Comparing **final values** and comparing **full execution traces** are different requirements.

### 20.2. Type-Level Independence Is Not Enough for Parallel Execution

`thenCombine` takes two futures whose parameters do not depend on each other in the **combining callback**, yet if code creates `futureB` inside `futureA`'s callback, the graph still has a dependency. Design should derive from **data needed to start each task**, not method names.

## 21. Common Misconceptions and Anti-Patterns

| Misconception or Anti-Pattern | Accurate Understanding |
| --- | --- |
| "`CompletableFuture<T>` is `T`." | A Future represents an eventual value or error, not an already available value. |
| "`thenApply` spawns a new thread." | Non-async continuations may run on the completing or attaching thread; no separate thread is promised. |
| "`thenApplyAsync` always spawns one fresh thread per callback." | It submits to an executor, which can reuse workers and bound concurrency. |
| "`thenCompose` is just another syntax for `thenApply`." | `thenCompose` flattens CompletionStage-returning functions, avoiding nested futures. |
| "`thenCompose` makes the whole application sequential." | It enforces data dependency on the child stage; unrelated tasks can still overlap. |
| "Calling `join` inside `thenApply` equals `thenCompose`." | `join` blocks workers, risking contention or deadlock; `thenCompose` chains without blocking. |
| "`thenCombine` automatically runs two sources in parallel." | It only merges two futures; tasks must be launched independently and resources must allow overlap. |
| "Two futures passing no data to each other are safe concurrently." | They may still mutate the same DB row, file, or mutable collection, causing effect conflicts. |
| "`thenCombine` runs its callback when one source finishes." | Requires **both** to complete normally. |
| "`allOf` returns `List<T>`." | It returns `CompletableFuture<Void>`; results must be collected once all succeed. |
| "After `allOf`, `join` on each future blocks to wait." | When `allOf` succeeds, component futures are already done; `join` merely reads ready values. |
| "`anyOf` always returns the fastest successful source." | The first finished future may be an error; `anyOf` can complete exceptionally. |
| "`applyToEither` treats `Optional.empty()` as an error." | Empty is still a normal completion of a future holding Optional. |
| "When a source fails, `thenApply` calls its mapper with `null`." | Success mappers are skipped; failure propagates to dependent stages. |
| "`exceptionally` suits replacing all errors with defaults." | Recover only when business rules allow; never mask auth, money, or bad-data errors. |
| "`whenComplete` transforms results like `handle`." | Primarily for observation, not recovery or result mapping. |
| "`orTimeout` closes HTTP connections upon expiration." | It fails the future with TimeoutException, without automatically stopping underlying I/O. |
| "`cancel(true)` guarantees interrupting `supplyAsync` tasks." | In `CompletableFuture`, `mayInterruptIfRunning` has no interrupt effect. |
| "`supplyAsync(blockingIo)` is non-blocking I/O." | Calling thread avoids waiting, yet the pool worker still blocks on I/O. |
| "Async is always faster than sequential code." | Scheduling, contention, queueing, and execution costs can slow things down; measure on real loads. |
| "A thread-safe accumulator suffices for pure tasks." | Atomic updates are still side effects and can depend on schedule. |
| "A record with `final` fields makes nested data deeply immutable." | Mutable List/object components still need defensive copies and ownership contracts. |
| "Tests using `Thread.sleep` are stable in CI." | Scheduling variance makes tests flaky; use test-controlled futures. |
| "Exceptional completion means the task never caused side effects." | Effects prior to the error may have executed; infrastructure needs idempotency/transactions. |

## 22. Practice Exercises With Solutions

### Exercise 1 — Identifying Type After `thenApply`

Given:

```java
CompletableFuture<String> source =
    CompletableFuture.completedFuture("functional");

var result = source.thenApply(String::length);
```

**Question:** What is `result`'s type? What does `join()` return?

**Answer:** `CompletableFuture<Integer>` and `result.join() == 10`. `thenApply` applies `String → Integer` when the source completes normally.

### Exercise 2 — Nested Future

```java
CompletableFuture<Integer> first =
    CompletableFuture.completedFuture(7);

CompletableFuture<CompletableFuture<String>> nested =
    first.thenApply(n ->
        CompletableFuture.completedFuture("id-" + n)
    );
```

**Task:** Rewrite so the result is `CompletableFuture<String>`, without calling `join` inside the callback.

**Answer:**

```java
CompletableFuture<String> flat =
    first.thenCompose(n ->
        CompletableFuture.completedFuture("id-" + n)
    );
```

When a callback returns a new Future, `thenCompose` flattens the stage and avoids unnecessary nesting.

### Exercise 3 — Which Tasks Can Start Independently?

A report needs:

1. Product list from system A by `categoryId`.
2. Exchange rate from system B by `currencyCode`.
3. Converting product prices using the exchange rate.

**Answer:** (1) and (2) are independent if `categoryId` and `currencyCode` are known upfront; launch both and use `thenCombine` with the price-conversion function. Step (3) depends on both products and exchange rate, so run it **after the combine point**. This assumes rates reflect consistent timing/versions per financial policy; concurrent execution alone does not ensure snapshot consistency.

### Exercise 4 — Fixing an Artificial Dependency

```java
// No need to wait for A before starting B:
// CompletableFuture<B> b =
//     loadA().thenCompose(a -> loadB());
```

**Task:** Show how to write it so A and B can progress concurrently.

**Suggested Answer:**

```java
// Application-defined functions and types:
CompletableFuture<A> a = loadA();
CompletableFuture<B> b = loadB();
CompletableFuture<R> combined =
    a.thenCombine(b, this::makeResult);
```

Here `loadA` and `loadB` must genuinely have no conflicting data or effect dependencies. `thenCombine` coordinates results; it does not start tasks on behalf of the loaders.

### Exercise 5 — Completion Order Is Not Collection Order

Given `List<CompletableFuture<Integer>>` with three futures at positions A, B, C. B finishes first, then C, finally A. Using `allOf` followed by iterating A, B, C to call `join()`, what order does the result have?

**Answer:** **A, B, C following task-list order**, not completion timing. `allOf` neither collects nor sorts results.

### Exercise 6 — Why Should `join` Not Sit Inside a Dependent Callback?

```java
// Anti-pattern:
// var result = findUser(id)
//     .thenApply(user -> findOrders(user.id()).join());
```

**Answer:** The callback can block a worker while waiting for `findOrders`, risking contention or deadlock if the same executor saturates. Use `thenCompose(user -> findOrders(user.id()))` to chain completions without blocking a thread on a child stage.

### Exercise 7 — `thenCombine` With Two Typed Values

```java
CompletableFuture<String> name =
    CompletableFuture.completedFuture("An");

CompletableFuture<Integer> age =
    CompletableFuture.completedFuture(20);
```

Create a `CompletableFuture<String>` holding `"An (20)"`.

**Answer:**

```java
CompletableFuture<String> label =
    name.thenCombine(
        age,
        (n, a) -> n + " (" + a + ")"
    );

System.out.println(label.join()); // An (20)
```

### Exercise 8 — What Does a Source Error Do to a Mapper?

```java
CompletableFuture<Integer> failed =
    CompletableFuture.failedFuture(
        new IllegalStateException("offline")
    );

var next = failed.thenApply(n -> n * 2);
```

**Answer:** Mapper `n -> n * 2` is not called on the success path; `next` completes exceptionally. Calling `next.join()` throws `CompletionException` wrapping `IllegalStateException`, not `0`.

### Exercise 9 — Choosing Error-Handling APIs

You want to:

1. Return `"cached"` if the source fails and caching is permitted.
2. Convert both success and failure into a status record.
3. Log the outcome without intending to alter it.

**Answer:** (1) `exceptionally`; (2) `handle`; (3) `whenComplete`. If fallback (1) needs to run **another async task**, consider `exceptionallyCompose`. Every choice must preserve domain error policy.

### Exercise 10 — `anyOf` When One Source Fails

Source A fails very fast; source B succeeds more slowly. Does `CompletableFuture.anyOf(A,B)` always return B's value?

**Answer:** No. `anyOf` completes with **whichever future finishes first**, even if it is an exception. It does not skip errors to await another success; a "first success" policy must be custom-designed.

### Exercise 11 — Difference Between Timeout and Cancellation

Call `future.orTimeout(100, TimeUnit.MILLISECONDS)` on a future representing a slow HTTP request. After 100ms, is the HTTP request guaranteed interrupted?

**Answer:** No. `orTimeout` changes the future's completion status if still incomplete; it does not ask the client to close the request or cancel underlying I/O. HTTP client timeouts/cancellation and proper resource cleanup are required.

### Exercise 12 — Fixing a Race Condition

```java
List<String> shared = new ArrayList<>();

CompletableFuture<Void> a =
    CompletableFuture.runAsync(() -> shared.add("A"));

CompletableFuture<Void> b =
    CompletableFuture.runAsync(() -> shared.add("B"));
```

**Question:** How can this shift to a model avoiding a shared mutable list?

**Answer:** Have each future produce its own list or `String` value, then combine via `thenCombine` into a new list:

```java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> "A");
CompletableFuture<String> b =
    CompletableFuture.supplyAsync(() -> "B");

CompletableFuture<List<String>> result =
    a.thenCombine(b, List::of);
```

Note that `a` and `b` in the solution are **replacements** for the original snippet, not duplicate declarations in the same scope. `List.of` returns an unmodifiable list of two immutable `String`s.

### Exercise 13 — Writing a Non-Sleeping Test

Verify that `thenCombine`'s callback does not run when only one future has completed.

**Suggested Answer:**

```java
CompletableFuture<Integer> a = new CompletableFuture<>();
CompletableFuture<Integer> b = new CompletableFuture<>();

CompletableFuture<Integer> sum =
    a.thenCombine(b, Integer::sum);

a.complete(2);
if (sum.isDone()) {
    throw new AssertionError("Combined too early");
}

b.complete(3);
if (sum.join() != 5) {
    throw new AssertionError("Unexpected sum");
}
```

No `Thread.sleep` needed. We directly control **completion order** of both sources.

### Exercise 14 — Converting Many Futures to a List

Given `List<CompletableFuture<String>> tasks`, describe how to create `CompletableFuture<List<String>>` succeeding only when all tasks succeed.

**Answer:** Use `CompletableFuture.allOf(tasks.toArray(CompletableFuture[]::new))`, then `thenApply(ignored -> tasks.stream().map(CompletableFuture::join).toList())`. `join` runs **only after `allOf` succeeds**, so every task already holds a normal result. Snapshot the task list if elsewhere it might be modified during the wait.

### Exercise 15 — Optional Lookup vs. System Failure

A method returns `CompletableFuture<Optional<User>>`. Source A completes normally with `Optional.empty()`, while source B can return a `User`. Another time A times out. Should the same fallback handle both situations?

**Answer:** Not by default. When empty from a successful query, `thenCompose` can check `isPresent` and invoke B. Upon timeout, future A **completed exceptionally**, requiring retry, error reporting, or explicit degraded mode; never convert timeouts into empty as that hides infrastructure failure.

### Exercise 16 — Reading a Task Graph and Choosing Operators

A report screen needs:

- A: fetch daily orders list.
- B: fetch daily tax rate.
- C: using the orders list, fetch customer details per customer.
- D: compute post-tax amounts from orders, customer details, and tax rate.

**Suggested Answer:** A and B can launch independently when the date is known. C has a **data dependency** on A, so use `thenCompose` to build detail futures, `sequence`-ing them across multiple customers. D awaits both A→C and B via `thenCombine` with a pure calculation function. Decide snapshot boundaries and consistent tax-rate timing; async alone does not create consistency.

### Exercise 17 — Two Data-Independent Tasks Sharing a Side Effect

Two tasks have independent inputs, yet both update the same database row. Should they run concurrently merely because `thenCombine` allows it?

**Answer:** Not enough justification. They are data-independent **yet effect-dependent**. Evaluate transactions, locks, isolation, optimistic versioning, update commutativity, and data semantics. Coordinate updates or use atomic writes instead of blindly wiring `thenCombine`.

## 23. Checklist for Designing `CompletableFuture` Pipelines

1. **Draw the dependency graph before picking APIs.** What inputs are needed to start each task?
2. **Keep types explicit:** `CompletableFuture<T>` represents a future value or error, not `T` itself.
3. **Use `thenApply` for `T → R`.** Prefer pure callbacks producing new values.
4. **Use `thenCompose` for `T → CompletionStage<R>`.** Avoid unnecessary nested futures and avoid blocking `join` inside continuations.
5. **Start independent tasks before `thenCombine`.** Avoid artificial sequential dependencies.
6. **Choose `thenCombine` when needing both values.** For pure actions, consider `thenAcceptBoth` or `runAfterBoth` with clear effect contracts.
7. **Choose `allOf` for many tasks.** Remember it returns `Future<Void>`; collect results only after all succeed.
8. **Never confuse `anyOf` with "first successful value."** It can complete exceptionally.
9. **Pick executors per workload.** Do not assume `Async`-suffixed callbacks are non-blocking I/O or automatically faster.
10. **Separate I/O and CPU pools when needed.** Monitor thread pool saturation, queue depth, latency, and contention.
11. **Do not block inside the graph when composition works.** Use `join/get` at boundaries permitted to wait, not mid-pool.
12. **Keep data and callbacks free of shared state.** Immutable snapshots and pure transforms reduce races.
13. **Distinguish normal completion, missing data, and infrastructure errors.** `CompletableFuture<Optional<T>>` cleanly captures three branches.
14. **Do not swallow errors with arbitrary defaults.** `exceptionally`/`handle` recover only when business rules allow.
15. **Use `whenComplete` for observation, not transformation.** Recognize what happens if an observer throws.
16. **Design timeouts and cancellation on both futures and I/O clients.** Future timeouts do not halt background tasks.
17. **Account for side effects executed prior to failure.** Transactions, idempotency, and retries belong in orchestration/infrastructure.
18. **Keep resource ownership explicit.** Executors, connections, and streams need opening, closing, and load-limiting policies.
19. **Test with controllable futures.** Verify success paths, dependency order, skipped success callbacks on failure, and cancellation.
20. **Do not rely on thread names or `Thread.sleep` for correctness.** Schedulers vary across environments.
21. **Do not infer parallel execution from types alone.** Infer overlap capability from the graph, executors, and workload traits.
22. **Favor clarity before creating generic combinators.** `sequence` helpers, error wrappers, and abstractions should reduce duplication or express domain concepts.
23. **Benchmark when optimizing.** Account for overhead, downstream caps, concurrency, contention, and p95/p99 failures.
24. **Preserve functional core / imperative shell.** Launch I/O in the shell; transform available data with pure functions where possible.

**Conclusion:** `thenApply` expresses **transforming an available result**, `thenCompose` chains **tasks depending on a previous value**, while `thenCombine` and `allOf` coordinate **independent results**. Together they build strongly typed asynchronous graphs, yet do not dictate thread counts, make side-effecting callbacks pure, or solve timeouts, cancellation, transactions, and consistency by themselves. By separating **data dependencies**, **effect dependencies**, and **execution mechanics**, you can leverage functional programming in Java to design composable, testable, and scalable pipelines while keeping concurrency risks under control.
