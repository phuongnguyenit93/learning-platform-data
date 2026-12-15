# thenCompose and Flattening Dependent Tasks in Java

**Topic:** Java 8 → Task Composition → thenCompose and flattening dependent tasks.

**CompletableFuture.thenCompose(...)** lets you connect **asynchronous tasks that depend on each other's results** without creating multiple layers of futures. When the first step returns a value **T**, and the next step takes **T** to produce a **CompletionStage<U>**, thenCompose returns a **CompletableFuture<U>** representing the final result after both steps complete.

Mental formula:

~~~text
Step 1:  CompletableFuture<T>
                       │ T
                       ▼
Step 2:       T -> CompletionStage<U>
                       │
                       ▼
thenCompose: CompletableFuture<U>

NOT: CompletableFuture<CompletableFuture<U>>
~~~

Business example: **load account → fetch that account's points → issue a coupon**. The next task cannot start with the right data until the previous step returns its result. thenCompose expresses this relationship as a pipeline instead of calling **join()** or **get()** midway to block the thread.

**thenCompose is a Java 8 API and remains applicable today.** The standalone programs in this lesson compile with **Java 17+**, with some parts using **record**, **CompletableFuture.failedFuture**, and **exceptionallyCompose** (APIs added after Java 8 will be noted). The principles of creating dependent stages, flattening, choosing an Executor, and error handling remain modern best practice.

## 1. Learning Objectives

After this lesson, you can:

1. Interpret the signature and contract of **thenCompose(Function<T, CompletionStage<U>>)**.
2. Distinguish **thenApply** from **thenCompose** when a callback returns a **plain value** versus a **future/stage**.
3. Identify and eliminate **CompletableFuture<CompletableFuture<T>>**.
4. Chain tasks **A → B → C**, where B needs A's result and C needs B's result.
5. Distinguish a dependent chain from independent tasks that can use **thenCombine** or **allOf**.
6. Understand when the callback is invoked, when the resulting future completes, and which thread/executor may run the callback.
7. Use **thenComposeAsync** with an explicit Executor; avoid assuming every callback runs on a new thread.
8. Handle errors from the source stage, the callback, and the returned stage; choose between **exceptionally**, **handle**, and **exceptionallyCompose**.
9. Understand the limits of timeout, cancellation, null, blocking, and resource management.
10. Write deterministic tests without sleep using **completedFuture**, incomplete futures, and **complete/completeExceptionally**.

## 2. What Are CompletableFuture and CompletionStage?

**CompletableFuture<T>** is a future that can complete normally with a value **T**, or complete exceptionally with an exception/cancellation. It also implements **CompletionStage<T>**, an interface that allows chaining actions when a stage completes.

In the CompletionStage model:

- Each stage may be pending, completed normally, or completed exceptionally.
- Methods like **thenApply**, **thenCompose**, **thenCombine**, **handle**, etc. create a **new dependent stage**.
- Only when a stage completes normally does a normal-completion callback have a chance to run.
- An error or cancellation may cause a dependent stage to complete exceptionally.
- **CompletableFuture** contains both waiting APIs (**join/get**) and task-composition APIs; you should prefer **stage composition** in business workflows rather than blocking threads between steps.

Visualizing the two layers:

~~~text
CompletionStage<T>:
  "Once data T is ready, continue with the related work"

CompletableFuture<T>:
  CompletionStage<T>
  + Future<T> (join/get/cancel...)
  + ability to complete via complete/completeExceptionally
~~~

A service API should consider **returning CompletionStage<T>** if callers only need composition and do not need permission to complete the future externally. Returning **CompletableFuture<T>** is still reasonable when your software needs CompletableFuture-specific capabilities.

**Note:** CompletionStage is a processing-chain abstraction; it **does not guarantee that the work itself runs asynchronously**; an already-completed stage with a lightweight callback may execute directly on the current thread.

## 3. Signature of thenCompose

On **CompletableFuture<T>**:

~~~java
<U> CompletableFuture<U> thenCompose(
        Function<? super T,
                ? extends CompletionStage<U>> fn);
~~~

This is an **abbreviated signature for learning**, not a standalone compilable Java snippet.

Meaning of each part:

- **T:** the value type of the current stage.
- **Function<? super T, ...>:** the callback that receives result T when the current stage completes normally.
- **CompletionStage<U>:** another stage representing the dependent task.
- **U:** the final value type.
- **CompletableFuture<U>:** the returned stage, which completes normally only after the stage returned by the callback completes normally.

This is the key point: the callback does **not** need to immediately return a value **U**; it is allowed to return work that may complete in the future.

### 3.1. Execution Sequence

~~~text
source: CompletableFuture<T>
           │
           ├── pending
           │      (callback has not run)
           │
           └── completed normally with T
                         │
                         ▼
                   call fn(T)
                         │
                         ▼
              CompletionStage<U> inner
                         │
                    ┌────┴────┐
                    │         │
                 pending   completed
                    │         │
                    └────┬────┘
                         ▼
              composed future receives U

If source fails → fn is not called → composed future fails.
If fn throws → composed future fails.
If inner fails → composed future fails.
~~~

**thenCompose does not "wait" by blocking a thread inside the composition call.** It registers a completion dependency. However, the callback you pass **can still contain blocking code**; thenCompose does not prevent that.

### 3.2. When Is the Second Stage Created?

In the expression:

~~~java
first.thenCompose(value -> fetchSecondAsync(value));
~~~

the call **fetchSecondAsync(value)** is invoked **after first completes normally**, because it needs the value of first.

If the code creates the second task **before** chaining the stage, those two tasks may have already started earlier, and the problem is no longer a pure dependency. Not only the method name, but also **when the function is called**, determines the actual workflow.

## 4. How Do thenApply and thenCompose Differ?

Rule of thumb:

- **thenApply:** use when the callback **transforms a value T into U**.
- **thenCompose:** use when the callback **transforms T into a CompletionStage<U>**, then **flattens** it into a single stage of U.

### 4.1. thenApply: Synchronous Result Transformation

~~~java
CompletableFuture<Integer> length =
        CompletableFuture.completedFuture("Java")
                .thenApply(String::length);

// length.join() == 4
~~~

This is an illustrative snippet; it requires importing CompletableFuture. **String::length** returns an integer, not a future, so thenApply is a natural fit.

### 4.2. thenApply Creates Nesting If the Callback Returns a Future

Suppose:

~~~java
CompletableFuture<String> userId =
        CompletableFuture.completedFuture("u42");
~~~

and a method:

~~~java
CompletableFuture<String> emailById(String id);
~~~

The method emailById is an **illustrative declaration**, assumed to return a future that will hold the email.

If you write:

~~~java
CompletableFuture<CompletableFuture<String>> nested =
        userId.thenApply(id -> emailById(id));
~~~

The resulting type is a **future of a future**:

~~~text
CompletableFuture<
    CompletableFuture<String>
>
~~~

**The outer future completes as soon as the callback returns the inner future**, not necessarily when the inner future already has the email. Callers must unwrap an extra layer of future, easily leading to waiting on the wrong stage or passing the wrong type into an API.

### 4.3. thenCompose: Flattening One Layer

~~~java
CompletableFuture<String> email =
        userId.thenCompose(id -> emailById(id));
~~~

Now the return type is:

~~~text
CompletableFuture<String>
~~~

**email** completes normally when the future returned by **emailById** completes normally. There is no longer a nested type.

| Criterion | thenApply | thenCompose |
|---|---|---|
| Callback normally returns | **U** | **CompletionStage<U>** |
| Returned future type | **CompletableFuture<U>** | **CompletableFuture<U>** (flattened) |
| If callback actually returns Future<U> | **CompletableFuture<Future<U>>** | Only usable if it is a **CompletionStage<U>** |
| Used for | Synchronous mapping, computation, formatting | Async API/DB call dependent on previous result |
| Automatically waits for inner stage? | **No**, inner is just a value | **Yes**, composed stage tracks inner |
| Equivalent in many languages | map | flatMap / bind |

**Do not pick thenCompose just because the scenario mentions "async".** If the callback simply computes a number or string, use thenApply. If the callback returns a stage, use thenCompose.

## 5. First Program: Comparing Nested Futures and Flattened Futures

Save as **ThenComposeBasicsDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;

public class ThenComposeBasicsDemo {
    static CompletableFuture<String> fetchEmailAsync(String userId) {
        // Simulates an already-available result; in a real system this may
        // return a stage from an HTTP client or async database.
        return CompletableFuture.completedFuture(
                userId + "@example.test");
    }

    public static void main(String[] args) {
        CompletableFuture<String> id =
                CompletableFuture.completedFuture("u42");

        CompletableFuture<CompletableFuture<String>> nested =
                id.thenApply(ThenComposeBasicsDemo::fetchEmailAsync);

        CompletableFuture<String> flat =
                id.thenCompose(ThenComposeBasicsDemo::fetchEmailAsync);

        System.out.println("nested=" + nested.join().join());
        System.out.println("flat=" + flat.join());
    }
}
~~~

Compile and run on Java 17+:

~~~bash
javac -encoding UTF-8 ThenComposeBasicsDemo.java
java ThenComposeBasicsDemo
~~~

**Stdout:**

~~~text
nested=u42@example.test
flat=u42@example.test
~~~

**Explanation:**

1. **id** has type CompletableFuture<String>.
2. **fetchEmailAsync** returns CompletableFuture<String>.
3. **thenApply** keeps the returned future as **a value** inside the outer future.
4. **nested.join().join()** requires two levels of join in this example: the outer future and then the inner future.
5. **thenCompose** tracks the inner stage, so **flat.join()** only needs to be called once at the program boundary.

The example uses **completedFuture** for deterministic output without network dependencies. It illustrates **composition**, without pretending that I/O calls actually ran in parallel. In a real application, fetchEmailAsync must be an API with an appropriate asynchronous mechanism.

**Do not copy the nested.join().join() pattern into callbacks** as a substitute for thenCompose. If the inner task is waiting for another thread in the same executor, joining mid-pipeline can cause starvation or deadlock.

## 6. Why Is It Called Flattening?

Suppose one operation produces another task:

~~~text
fetchUserAsync("u42")
    └── CompletableFuture<User>
          └── user -> fetchOrdersAsync(user.id())
                         └── CompletableFuture<List<Order>>
~~~

Using **thenApply** yields:

~~~text
CompletableFuture<CompletableFuture<List<Order>>>
~~~

Using **thenCompose**:

~~~text
CompletableFuture<List<Order>>
~~~

You can think of this as **flatMap** in an asynchronous context. The result is inside a "future box". The callback returns another "future box", and thenCompose **connects the two completion states into one result stage**.

### 6.1. Flattening an Existing Nested Future

If you have already received a nested value:

~~~java
CompletableFuture<CompletableFuture<String>> nested =
        CompletableFuture.completedFuture(
                CompletableFuture.completedFuture("done"));
~~~

You can use:

~~~java
CompletableFuture<String> flat =
        nested.thenCompose(
                java.util.function.Function.identity());

// flat.join().equals("done") is true.
~~~

This is an illustrative snippet requiring CompletableFuture to be imported. **Function.identity()** returns the inner stage itself, and thenCompose flattens exactly one layer. If there are multiple nested layers, you must compose accordingly or redesign the pipeline to avoid creating extra layers in the first place.

### 6.2. thenCompose Does Not Add Another Layer of Error or Result

The final composed future has the exact value type U. When the inner stage completes **exceptionally**, the composed future also completes exceptionally; it does not return a Future holding an error as a normal payload.

Flattening operates **on completion state**, not just as a type cast. You cannot replace thenCompose with a cast from CompletableFuture<CompletableFuture<T>> to CompletableFuture<T>.

## 7. Dependent Task Chain A → B → C

Consider the workflow:

1. **loadAccount(id)** returns **CompletableFuture<Account>**.
2. Once Account is available, **loadPoints(account)** returns **CompletableFuture<Integer>**.
3. Once points are available, **issueCoupon(points)** returns **CompletableFuture<String>**.

Each step needs the result of the previous step, so thenCompose is used to chain them together.

Save as **DependentWorkflowDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;

public class DependentWorkflowDemo {
    record Account(int id, String tier) {}

    static CompletableFuture<Account> loadAccount(int id) {
        return CompletableFuture.completedFuture(
                new Account(id, "GOLD"));
    }

    static CompletableFuture<Integer> loadPoints(Account account) {
        return CompletableFuture.completedFuture(
                account.id() * 10);
    }

    static CompletableFuture<String> issueCoupon(int points) {
        String coupon = points >= 200 ? "VIP" : "STD";
        return CompletableFuture.completedFuture(coupon);
    }

    public static void main(String[] args) {
        CompletableFuture<String> coupon =
                loadAccount(21)
                        .thenCompose(
                                DependentWorkflowDemo::loadPoints)
                        .thenCompose(
                                DependentWorkflowDemo::issueCoupon);

        System.out.println("coupon=" + coupon.join());
    }
}
~~~

~~~bash
javac -encoding UTF-8 DependentWorkflowDemo.java
java DependentWorkflowDemo
~~~

**Stdout:**

~~~text
coupon=VIP
~~~

**Actual data flow:**

~~~text
loadAccount(21)                 -> Account(id=21, tier=GOLD)
    thenCompose(loadPoints)     -> 210
    thenCompose(issueCoupon)    -> VIP
    join at main                -> "VIP"
~~~

**Note:** The mock functions return **completedFuture** for ease of learning and fixed output. A real asynchronous database query API may return an incomplete future; the thenCompose logic remains the same.

For methods like **loadAccount** or **issueCoupon**, design a clear contract: should a "not found" error be an exceptional completion, an Optional value, or a result object? thenCompose does not choose that business policy for you.

## 8. Calling the Dependent Step Only After the Previous Step Completes

Do not think of thenCompose as running all callbacks immediately upon registration. If the source future has not completed yet, the mapper must wait for the source's value.

To prove this without Thread.sleep, we can create **incomplete CompletableFutures** and complete each step manually.

Save as **DependentCompletionDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicBoolean;

public class DependentCompletionDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> source =
                new CompletableFuture<>();

        CompletableFuture<String> inner =
                new CompletableFuture<>();

        AtomicBoolean mapperCalled =
                new AtomicBoolean(false);

        CompletableFuture<String> composed =
                source.thenCompose(id -> {
                    mapperCalled.set(true);
                    return inner;
                });

        System.out.println("before="
                + mapperCalled.get() + ","
                + composed.isDone());

        source.complete(7);

        System.out.println("afterSource="
                + mapperCalled.get() + ","
                + composed.isDone());

        inner.complete("ok-7");

        System.out.println("afterInner="
                + composed.isDone() + ","
                + composed.join());
    }
}
~~~

~~~bash
javac -encoding UTF-8 DependentCompletionDemo.java
java DependentCompletionDemo
~~~

**Stdout:**

~~~text
before=false,false
afterSource=true,false
afterInner=true,ok-7
~~~

**Explanation:**

- Initially source is still pending, so the mapper has not run.
- **source.complete(7)** triggers the mapper (in this single-threaded example) and the mapper returns **inner**.
- Even though source has completed, **composed remains pending** because inner has not completed.
- When **inner.complete("ok-7")** is called, composed completes with inner's exact value.

This is a very clear way to test **state and dependency ordering** without depending on thread pool or network latency.

**Do not infer from this example that the thenCompose callback always runs on the thread calling complete.** That is merely the behavior in this specific test setup. The next section explains CompletionStage's threading policy.

## 9. thenCompose Does Not Mean "Create a Parallel Task"

All three snippets below are syntactically valid, but their execution semantics differ.

~~~java
// Suppose source is CompletableFuture<Integer>.
CompletableFuture<Integer> immediate =
        source.thenCompose(
                n -> CompletableFuture.completedFuture(n + 1));
~~~

The callback returns an already-completed future. No I/O or new thread is forced to happen.

~~~java
CompletableFuture<Integer> asynchronous =
        source.thenCompose(
                n -> CompletableFuture.supplyAsync(() -> n + 1));
~~~

The inner step is submitted by **supplyAsync** to the default executor (on standard CompletableFuture, typically ForkJoinPool.commonPool), so real scheduling occurs. However, you must consider load, task type, and executor policy.

~~~java
CompletableFuture<Integer> transformed =
        source.thenApply(n -> n + 1);
~~~

If you are only adding a number, **thenApply** is simpler and avoids creating an unnecessary new future inside the callback.

**thenCompose is a composition operator**, whereas "which executor actually runs asynchronously" is a matter of **the API producing the stage** and the Async variant you use.

## 10. thenCompose, thenComposeAsync, and Executor

Three main overloads:

~~~java
source.thenCompose(fn);

source.thenComposeAsync(fn);

source.thenComposeAsync(fn, executor);
~~~

This is an illustrative snippet in which **source**, **fn**, and **executor** are already declared with matching types.

| API | Where is the Mapper executed? | When to use? |
|---|---|---|
| **thenCompose(fn)** | May run on the thread completing source or a thread calling a completion method per contract | Lightweight mapper that only selects and returns the next stage |
| **thenComposeAsync(fn)** | Via source's default async execution facility | When the mapper needs to run through the default async mechanism |
| **thenComposeAsync(fn, executor)** | Via the specified Executor | When resource control or load/thread isolation is needed |
| **supplyAsync(supplier, executor)** | Runs supplier in executor | Creating a stage for work that produces a result via a supplier |

**Important about non-Async thenCompose:** The callback may run **directly on the thread completing source**, or another thread allowed to invoke a completion method. Do not rely on a specific thread name or assume it is always the main thread.

**Important about thenComposeAsync:** It controls how the **mapper** is executed. The mapper must still **return a CompletionStage**. It does not magically turn a long synchronous I/O call into a non-blocking API; if the mapper calls a blocking HTTP client, the thread running the mapper is still blocked.

### 10.1. About ForkJoinPool.commonPool

On standard CompletableFuture, Async methods that do not take an Executor typically use **ForkJoinPool.commonPool()** (or the fallback mechanism described in the API when the common pool has insufficient parallelism). Subclasses can override defaultExecutor, so the exact answer depends on the implementation.

**Avoid accidentally putting lots of long-blocking I/O on the common pool** in a server. Use an appropriate Executor or a non-blocking I/O API when needed. Thread pools are bounded, so under high concurrency you must control queues and task rejection.

### 10.2. When Should You Use thenComposeAsync?

If the mapper really only performs:

~~~java
id -> asyncClient.fetch(id)
~~~

then **thenCompose** is usually sufficient, because the mapper quickly returns a stage and the client API does the heavy asynchronous work elsewhere.

If the mapper performs expensive computation, requires thread/context isolation, or needs a specific execution policy, consider **thenComposeAsync(..., executor)**. You can also separate the synchronous computation using **thenApplyAsync(...)** and then compose the I/O stage afterward.

### 10.3. A Passed Executor's Lifecycle Is Not Managed Automatically

If you create an ExecutorService yourself, you are responsible for calling **shutdown** at the right time. In real applications, many services share an executor managed by the application lifecycle; do not create a new pool per request.

## 11. Full Example Actually Using ExecutorService

Save as **ThenComposeExecutorDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThenComposeExecutorDemo {
    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Integer> first =
                    CompletableFuture.supplyAsync(
                            () -> 21,
                            executor);

            CompletableFuture<String> result =
                    first.thenComposeAsync(
                            n -> CompletableFuture.supplyAsync(
                                    () -> "ID-" + (n * 2),
                                    executor),
                            executor);

            System.out.println("result=" + result.join());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ThenComposeExecutorDemo.java
java ThenComposeExecutorDemo
~~~

**Stdout:**

~~~text
result=ID-42
~~~

**Explanation:**

1. **first** is created via supplyAsync on an executor with two worker threads.
2. **thenComposeAsync** schedules the mapper through the specified executor.
3. The mapper creates another CompletableFuture via **supplyAsync** and returns that stage.
4. thenCompose combines the two steps: the final future has type **String**, not a nested future.
5. **join() is only in main**, serving as the boundary waiting for the result of the entire example.
6. **shutdown()** is called in finally so the ExecutorService does not stay alive indefinitely.

**Do not print thread names or worker log ordering as predictable stdout**: scheduling across threads can vary. Checking only the **result value** is stable.

**This example uses a pool size of 2 for illustration, not as a production pool-sizing guideline.** Across different I/O, CPU, workload, and SLA profiles, executor architectures vary.

## 12. thenCompose vs. thenCombine: Dependent vs. Independent

A rule about data flow:

- If **B needs A's result** to know what to do, use **thenCompose**.
- If **A and B are independent**, you can **start both**, then combine their results with **thenCombine**.
- If you need to gather a collection of independent tasks, you can use **allOf** or an appropriate collector.

### 12.1. Two Dependent Tasks

~~~text
loadUser(userId)
        │ User
        ▼
loadOrders(user.id())
        │ Orders
        ▼
buildSummary(orders)
~~~

You can write:

~~~java
CompletableFuture<Summary> summary =
        loadUser(userId)
                .thenCompose(user -> loadOrders(user.id()))
                .thenApply(orders -> buildSummary(orders));
~~~

This is an **illustrative snippet**, assuming the User, Summary types and methods are defined. **loadOrders** depends on user.id, so it cannot start with the proper argument before User is available.

### 12.2. Two Independent Tasks

If **loadProduct(sku)** and **loadStock(sku)** both only need the available SKU, you can start both first:

~~~java
CompletableFuture<Product> productFuture =
        loadProduct(sku);

CompletableFuture<Stock> stockFuture =
        loadStock(sku);
~~~

Then:

~~~java
CompletableFuture<Quote> quoteFuture =
        productFuture.thenCombine(
                stockFuture,
                (product, stock) -> buildQuote(product, stock));
~~~

**thenCombine** completes normally after **both input stages** complete normally and the combining callback returns Quote.

If **reserveAsync(quote)** then depends on Quote, continue with **thenCompose**:

~~~java
CompletableFuture<Reservation> reservation =
        quoteFuture.thenCompose(this::reserveAsync);
~~~

These are illustrative snippets, not standalone runnable classes.

**Do not use a thenCompose chain to force two truly independent tasks to run sequentially** if the goal is to leverage concurrency. Conversely, do not start operations in parallel when they genuinely depend on each other or require strict transactional ordering.

## 13. Full Example: Independent First, Dependent Later

Save as **CombineAndComposeDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;

public class CombineAndComposeDemo {
    record Product(String sku, int unitPrice) {}
    record Stock(int available) {}
    record Quote(String sku, int unitPrice, int available) {}

    static CompletableFuture<Product> loadProduct(String sku) {
        return CompletableFuture.completedFuture(
                new Product(sku, 120));
    }

    static CompletableFuture<Stock> loadStock(String sku) {
        return CompletableFuture.completedFuture(
                new Stock(3));
    }

    static CompletableFuture<String> reserve(Quote quote) {
        return CompletableFuture.completedFuture(
                quote.sku() + ":" + quote.available()
                        + ":" + quote.unitPrice());
    }

    public static void main(String[] args) {
        CompletableFuture<Product> product =
                loadProduct("B-17");

        CompletableFuture<Stock> stock =
                loadStock("B-17");

        CompletableFuture<String> reservation =
                product.thenCombine(
                        stock,
                        (p, s) -> new Quote(
                                p.sku(),
                                p.unitPrice(),
                                s.available()))
                        .thenCompose(
                                CombineAndComposeDemo::reserve);

        System.out.println("reservation=" + reservation.join());
    }
}
~~~

~~~bash
javac -encoding UTF-8 CombineAndComposeDemo.java
java CombineAndComposeDemo
~~~

**Stdout:**

~~~text
reservation=B-17:3:120
~~~

**Explanation:**

- **product** and **stock** do not depend on each other; in a real system, async calls can run concurrently.
- **thenCombine** merges the two values into a Quote.
- **reserve** depends on Quote, so **thenCompose** is used.
- The resulting future only carries a **String** representing Reservation in this mock example.
- All fake clients in the demo return completedFuture to illustrate deterministic data flow; do not infer that real concurrency is occurring here.

### 13.1. When the Second Needs Data from the First

If loadStock requires a property only available after loadProduct, write:

~~~java
CompletableFuture<Quote> quote =
        loadProduct(sku).thenCompose(product ->
                loadStock(product.sku()).thenApply(stock ->
                        new Quote(
                                product.sku(),
                                product.unitPrice(),
                                stock.available())));
~~~

This is an **illustrative snippet** within a class defining the Product, Stock, Quote records and corresponding methods. **thenApply** inside is appropriate because constructing Quote is synchronous computation; **thenCompose** outside is appropriate because loadStock returns CompletableFuture.

**This is a very common combination pattern:** an async step returns a future, and inside it thenApply is used to convert that future's result into the final value.

## 14. allOf Does Not Replace thenCompose

**CompletableFuture.allOf(...)** waits for a set of futures to complete and returns **CompletableFuture<Void>**. It does not automatically return a List of results.

Example when three independent futures have been created:

~~~java
CompletableFuture<String> a =
        CompletableFuture.completedFuture("A");

CompletableFuture<String> b =
        CompletableFuture.completedFuture("B");

CompletableFuture<String> c =
        CompletableFuture.completedFuture("C");

CompletableFuture<String> combined =
        CompletableFuture.allOf(a, b, c)
                .thenApply(ignored ->
                        a.join() + b.join() + c.join());

// combined.join() == "ABC"
~~~

This is an illustrative snippet requiring CompletableFuture to be imported.

Here **join() inside thenApply** only reads futures that **allOf** has already confirmed completed normally. It **does not wait on an incomplete task** on the success path. However, if any component future fails, **allOf will complete exceptionally** and thenApply will not run; additional error handling is needed if the business logic requires partial success.

If each step **depends on the result of the previous step**, allOf does not replace thenCompose. It is suitable when the set of tasks is known and can complete independently.

### 14.1. Do Not Equate thenCombine with thenCompose

**thenCombine** takes **two existing stages**, and the callback receives **two values**. **thenCompose** takes **one stage and a callback that produces the next stage from the first value**.

Using the wrong method can cause unnecessary serialization, race conditions, or APIs that return hard-to-handle nested futures.

## 15. How Do Errors Propagate Through a thenCompose Chain?

There are three basic failure points:

1. **Source future** completes exceptionally → the thenCompose callback **does not run**, and the final future fails.
2. **Callback** throws an exception when called → the final future completes exceptionally.
3. **Inner CompletionStage** returned by the callback completes exceptionally → the final future also completes exceptionally.

~~~text
source fails ─────────────────────────────► composed fails
source ok ──► mapper throws ──────────────► composed fails
source ok ──► mapper returns inner ──fails► composed fails
source ok ──► mapper returns inner ──ok───► composed succeeds
~~~

**thenCompose does not automatically retry, swallow exceptions, or turn errors into default values.** Handle errors with dedicated stages and define a clear business policy.

### 15.1. Distinguishing join and get

- **join()** may block until the stage completes; on error it typically throws unchecked **CompletionException** containing the cause.
- **get()** may block and typically throws checked **ExecutionException** when the task fails; it can also throw InterruptedException while waiting.
- For cancellation, you may encounter **CancellationException** depending on how the stage was cancelled.
- Exceptions may have wrapper layers. When logging or routing policies, inspect the cause rather than assuming the outermost Throwable is always the business error itself.

**Do not call get/join between pipeline steps** just to extract T and start B; use thenCompose to register B without blocking.

## 16. Full Example: Source Error, Inner Error, and Recovery

Save as **ThenComposeFailureDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicBoolean;

public class ThenComposeFailureDemo {
    public static void main(String[] args) {
        AtomicBoolean mapperCalled = new AtomicBoolean(false);

        CompletableFuture<String> sourceFailed =
                CompletableFuture.failedFuture(
                        new IllegalStateException("not-found"));

        CompletableFuture<String> chained =
                sourceFailed.thenCompose(value -> {
                    mapperCalled.set(true);
                    return CompletableFuture.completedFuture(
                            value + "!");
                });

        System.out.println("mapperCalled=" + mapperCalled.get());

        try {
            chained.join();
        } catch (CompletionException ex) {
            System.out.println("sourceCause="
                    + ex.getCause().getClass().getSimpleName()
                    + ":" + ex.getCause().getMessage());
        }

        CompletableFuture<String> innerFailed =
                CompletableFuture.completedFuture("ok")
                        .thenCompose(value ->
                                CompletableFuture.failedFuture(
                                        new IllegalArgumentException(
                                                "inner")));

        try {
            innerFailed.join();
        } catch (CompletionException ex) {
            System.out.println("innerCause="
                    + ex.getCause().getClass().getSimpleName()
                    + ":" + ex.getCause().getMessage());
        }

        CompletableFuture<String> recovered =
                sourceFailed.exceptionallyCompose(ex ->
                        CompletableFuture.completedFuture(
                                "fallback"));

        System.out.println("recovery=" + recovered.join());
    }
}
~~~

~~~bash
javac -encoding UTF-8 ThenComposeFailureDemo.java
java ThenComposeFailureDemo
~~~

**Stdout:**

~~~text
mapperCalled=false
sourceCause=IllegalStateException:not-found
innerCause=IllegalArgumentException:inner
recovery=fallback
~~~

**Explanation:**

- **sourceFailed** completes exceptionally from the start, so the normal callback **does not run**.
- **innerFailed** represents an error from the second dependent step, and the error is surfaced through the composed future.
- **exceptionallyCompose** provides a **recovery stage** when upstream fails.
- **failedFuture(...) was added in Java 9**, **exceptionallyCompose(...) in Java 12**. This program uses Java 17+, so both are supported today.
- If Java 8 source compatibility is required, you can create an incomplete future and call **completeExceptionally**, and write recovery via **handle(...).thenCompose(...)** when exceptionallyCompose is unavailable.

### 16.1. What If the Mapper Itself Throws?

~~~java
CompletableFuture<String> failed =
        CompletableFuture.completedFuture("u42")
                .thenCompose(id -> {
                    throw new IllegalArgumentException("invalid");
                });
~~~

This is an illustrative snippet. The composed future completes exceptionally with the error from the mapper. **You do not need a try/catch around thenCompose to catch errors occurring later in the callback**; instead attach an error-handling stage or handle errors at the join/get boundary.

### 16.2. What If Inner Completes Slowly and Then Fails?

The composed future remains incomplete while inner is pending. When inner is completed via **completeExceptionally**, the composed future also completes exceptionally. The dependent logic in thenCompose does not perform retry or timeout by itself.

## 17. exceptionally, handle, whenComplete, and exceptionallyCompose

These methods serve different purposes:

| API | When does it run? | Typical result | Used for |
|---|---|---|---|
| **exceptionally(fn)** | When the stage completes exceptionally | A recovery value **T** | Synchronous fallback |
| **handle(fn)** | When the stage completes normally or exceptionally | Value **U** returned by handler | Transforming both success and failure |
| **whenComplete(action)** | When the stage finishes with success or error | Observes result, not primarily for changing outcome | Logging/metrics |
| **exceptionallyCompose(fn)** | When the stage fails | Recovery **CompletionStage<T>** | **Asynchronous** fallback |
| **thenCompose(fn)** | When the stage succeeds | Next **CompletionStage<U>** | Dependent async step |

### 17.1. Synchronous Fallback

~~~java
CompletableFuture<String> result =
        loadAsync(id)
                .exceptionally(error -> "not-available");
~~~

This is an illustrative snippet assuming loadAsync returns CompletableFuture<String>. **exceptionally** returns a plain String value without needing another future.

### 17.2. Asynchronous Fallback

~~~java
CompletableFuture<String> result =
        primaryClient(id)
                .exceptionallyCompose(error ->
                        backupClient(id));
~~~

This is an illustrative snippet; the clients return CompletionStage<String> or CompletableFuture<String>. When primary fails, backup is called and the resulting future tracks backup's completion.

**exceptionallyCompose is the intentional counterpart to thenCompose for the failure path**, suitable on Java 12+. Do not force a fallback future into **exceptionally** and call join inside the handler to wait.

### 17.3. handle and Observing Errors

~~~java
CompletableFuture<String> safe =
        source.handle((value, error) ->
                error == null ? value : "default");
~~~

This is an illustrative snippet assuming source holds a String. The handler runs for both success and failure and can change the outcome. If you only want to log, use **whenComplete** to avoid accidentally swallowing errors by returning a default value everywhere.

### 17.4. Where to Place Recovery in a Pipeline?

~~~java
loadUserAsync(id)
        .thenCompose(this::loadOrdersAsync)
        .thenCompose(this::chargeAsync)
        .exceptionally(this::mapError);
~~~

This is an illustrative snippet within a class containing appropriately typed methods. Recovery at the end of the chain handles errors from **any stage** before it. If policy requires handling loadUser errors separately without masking charge errors, place the handler at the corresponding segment.

**Do not write an exceptionally at the end of a pipeline that always returns "success"** if operations like payment or ordering have external side effects. Fallbacks must preserve business semantics.

## 18. Timeout Does Not Automatically Cancel Source Work

Starting in **Java 9**, CompletableFuture provides:

~~~java
future.orTimeout(2, TimeUnit.SECONDS);
future.completeOnTimeout(fallbackValue, 2, TimeUnit.SECONDS);
~~~

This is an illustrative snippet requiring TimeUnit to be imported and appropriate future variables.

- **orTimeout** completes **the receiving CompletableFuture itself** with TimeoutException if it has not completed within the deadline.
- **completeOnTimeout** completes **the receiving CompletableFuture itself** with the fallback value if the deadline expires.
- These methods **return the same future object** they were called on, not a separate timeout stage.
- They do not guarantee **stopping actual I/O** or cancelling external work; timeouts/cancellations must also be configured in the HTTP client, DB client, or corresponding API.

### 18.1. Wrapping Timeout at the Right Boundary

~~~java
CompletableFuture<Result> composed =
        fetchUserAsync(userId)
                .thenCompose(this::fetchResultAsync);

CompletableFuture<Result> limited =
        composed.orTimeout(2, TimeUnit.SECONDS);
~~~

This is an illustrative snippet within a class defining Result and the corresponding methods.

**Be careful:** Because **orTimeout** mutates the same composed object, if that future is shared among multiple callers, applying a timeout to it can affect everyone observing that future.

On Java 9+, **copy()** can create an independent dependent future and attach a timeout to it if you want to prevent the original future from being completed by the timeout:

~~~java
CompletableFuture<Result> localView =
        composed.copy().orTimeout(2, TimeUnit.SECONDS);
~~~

This is an illustrative snippet. **copy does not cancel source work**; it only creates a separate observation path. Depending on the system, timeout and cancellation policies may need to be managed at a higher layer.

### 18.2. Timeout Is Not Retry

If a system makes a slow API call and times out, **retrying** can trigger side effects (placing an order, charging money) a second time. thenCompose and orTimeout do not make retries safe automatically. For operations with side effects, you need an idempotency key or appropriate business contract.

**Do not assume TimeoutException means the server did not process the request**; it only says the client did not receive a response within the allotted window.

## 19. Cancellation and thenCompose

**CompletableFuture.cancel(...)** causes the future to complete exceptionally via cancellation. In CompletableFuture, the **mayInterruptIfRunning** parameter has no effect in guaranteeing interruption of a running computation; this is an important difference compared to some other Future implementations.

When cancelling the future resulting from thenCompose:

- There is no general contract that all upstream and inner futures will be cancelled in reverse.
- Underlying I/O work may continue running if the API has no dedicated cancellation mechanism.
- Cancelling the source future can cause dependent stages to complete exceptionally; however, that is not proof that external work has completely stopped.
- When cancellation is an important requirement, a cancellation/resource propagation policy is needed at the service/client layer.

### 19.1. Deterministic Example: Cancelling the Composed Future Does Not Cancel Inner

Save as **ThenComposeCancellationDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;

public class ThenComposeCancellationDemo {
    public static void main(String[] args) {
        CompletableFuture<String> source =
                new CompletableFuture<>();

        CompletableFuture<String> inner =
                new CompletableFuture<>();

        CompletableFuture<String> composed =
                source.thenCompose(value -> inner);

        source.complete("ok");
        composed.cancel(false);

        System.out.println("composedCancelled="
                + composed.isCancelled());

        System.out.println("sourceCancelled="
                + source.isCancelled());

        System.out.println("innerCancelled="
                + inner.isCancelled());
    }
}
~~~

~~~bash
javac -encoding UTF-8 ThenComposeCancellationDemo.java
java ThenComposeCancellationDemo
~~~

**Stdout with standard CompletableFuture:**

~~~text
composedCancelled=true
sourceCancelled=false
innerCancelled=false
~~~

**Lesson:** Cancelling the future representing the composed result **does not automatically propagate cancellation to already-created futures**. For clients with real requests, design an explicit cancellation/abort mechanism when needed.

**Do not use this result to generalize that cancellation behaves identically in every direction and across every CompletionStage implementation.** Rely on the contract of the implementation you use, especially when integrating third-party frameworks.

## 20. null: A Null Value vs. a Null Stage

A **CompletableFuture<String>** can complete normally with a **null value** if the contract allows it:

~~~java
CompletableFuture<String> valid =
        CompletableFuture.completedFuture("ok")
                .thenCompose(value ->
                        CompletableFuture.completedFuture(null));

// valid.join() == null
~~~

This is an illustrative snippet. A **null payload** is sometimes allowed in CompletableFuture, though many business APIs should use **Optional**, an explicit result type, or a specific error to avoid ambiguity.

Conversely, **the mapper of thenCompose must return a CompletionStage** and must not return a **null stage**:

~~~java
CompletableFuture<String> invalid =
        CompletableFuture.completedFuture("ok")
                .thenCompose(value -> null);
~~~

The snippet above creates a stage that completes exceptionally with **NullPointerException** when the callback returns null. This is not the way to represent "no result".

**If data is not found:** Choose a sensible contract such as **CompletionStage<Optional<User>>**, **CompletionStage<Result<User>>**, or exceptional completion. Do not use a **null stage** to signal absence.

## 21. Do Not Block Threads Inside thenCompose

An anti-pattern:

~~~java
// Illustrative snippet DO NOT USE:
CompletableFuture<String> result =
        fetchUserAsync(id)
                .thenApply(user ->
                        fetchOrdersAsync(user.id()).join()
                                .toString());
~~~

Problems:

- **join() can block the thread** running the callback.
- If that thread is needed to process completion of the inner future, there is a risk of **thread starvation/deadlock**.
- The pipeline becomes harder to modify and harder to handle timeouts/cancellations on.
- Readers may think thenApply is a lightweight transformation while it is actually waiting on I/O.

**Replace with:**

~~~java
CompletableFuture<String> result =
        fetchUserAsync(id)
                .thenCompose(user ->
                        fetchOrdersAsync(user.id()))
                .thenApply(Object::toString);
~~~

This is an illustrative snippet with APIs returning matching types. **thenCompose** links the two stages without blocking on the inner future inside the callback.

### 21.1. Is join Ever Allowed?

**Yes**, when placed at the appropriate boundary:

- In **main** of a CLI example to wait for the result before exiting.
- In a synchronous adapter whose contract permits blocking, with proper timeout/cancellation.
- After **allOf** once the futures are known to have completed normally, join can be used to read completed payloads without waiting further on the success path.
- In unit tests to assert the value of a completed stage.

Do not use **join/get between dependent steps** as the primary composition mechanism.

### 21.2. Async Is Not Automatically Non-Blocking

Calling **CompletableFuture.supplyAsync(() -> blockingHttpCall(), executor)** moves the blocking work onto the executor, but **blockingHttpCall** still blocks **a thread**. It does not turn blocking I/O into non-blocking I/O. Under heavy load, choose an appropriate HTTP client/DB driver and executor model to avoid exhausting threads.

## 22. Do Not Confuse Concurrency with Dependency

Compare two workflows:

~~~text
Workflow A: sequential dependency

userFuture
   └─ thenCompose(user -> loadOrders(user.id()))
         └─ thenCompose(orders -> charge(orders))

loadOrders must know user; charge must know orders.

Workflow B: independent then merged

productFuture ──┐
                ├─ thenCombine(...) ── thenCompose(reserveAsync)
stockFuture ────┘

Product and stock can be started independently.
Reserve must wait for the merged Quote.
~~~

**thenCompose does not promise to run faster than a synchronous chain**; its main benefit is **not needing to block to obtain intermediate results** and allowing event-driven completion. Performance depends on the I/O client, executor, amount of work, retry policy, downstream bottlenecks, and processing time.

If two steps have a real dependency, trying to run them in parallel out of order is more dangerous than being slow. Concurrency optimization must preserve the true data flow.

## 23. Notes on Backpressure and System Load

Having a non-blocking chain does not mean the system can accept unlimited tasks. Each invocation may allocate futures, callbacks, requests, or tasks on an executor.

Risks:

1. **Creating too many futures** at once → memory pressure.
2. **Unbounded executor queue** → growing backlog and latency.
3. **Unbounded downstream I/O concurrency** → overloading DBs/APIs.
4. **Timeout only on the future** without aborting the request → actual work continues consuming resources.
5. **Unbounded retries** → failure amplification.
6. **Long-running work inside a non-async callback** → holds the source-completing thread for too long.

Appropriate mitigations depend on the system:

- Use a **bounded executor**, bulkhead, semaphore, or concurrent-request limit.
- Use async clients that support real timeouts and cancellation.
- Monitor metrics for queue depth, latency, and error rates.
- Use consistent deadlines and idempotency when retrying.
- Use **bounded fan-out** rather than launching millions of requests at once just because thenCombine/allOf are easy to write.

**thenCompose does not provide backpressure by itself.** That is the responsibility of the workload orchestration layer.

## 24. Do Not Lose Request, Logging, and Transaction Context

Because callbacks can run on different threads, state attached to **ThreadLocal**—such as transaction context, security context, or logging MDC—**is not automatically propagated across every CompletableFuture stage**.

For example:

~~~java
source.thenCompose(value ->
        asyncClient.fetch(value));
~~~

Which thread runs the callback depends on how the stage completes and which Async variant is used. Do not assume that **requestId**, security principal, or transaction state stored in ThreadLocal on the future-creating thread will still be present when the callback runs.

Typical solutions:

- **Pass explicit context** or a DTO holding the required fields.
- Use framework-supported context propagation mechanisms and test them.
- Keep transaction boundaries aligned with asynchronous work; do not expect a thread-bound database transaction to span every stage.

**Do not rely on the log order of tasks running in parallel** to infer chronological order. Attach a correlation ID and log structured events.

## 25. Designing APIs That Return CompletionStage

An asynchronous service might declare:

~~~java
interface UserClient {
    CompletionStage<User> findById(String id);
}

interface OrderClient {
    CompletionStage<Orders> findByUserId(String userId);
}
~~~

This is an **illustrative signature snippet**, requiring User and Orders types to be defined and CompletionStage imported.

Another service can then write:

~~~java
CompletionStage<Orders> orders =
        userClient.findById(id)
                .thenCompose(user ->
                        orderClient.findByUserId(user.id()));
~~~

The signature of **CompletionStage.thenCompose** allows the mapper to return **CompletionStage<U>**, without requiring every library to expose the concrete CompletableFuture<U> type.

**Benefit:** Callers can continue composing without coupling directly to how the client completes the future. However, the returned object may be an arbitrary implementation; do not assume every stage is a CompletableFuture or exposes CompletableFuture-specific methods.

### 25.1. Avoid Returning a Future That Outsiders Can Complete When Unnecessary

When an API only provides composition, **CompletionStage** is an appropriate return type. With CompletableFuture, APIs such as **copy()** and **minimalCompletionStage()** (added in Java 9+) exist for cases where you want to restrict how callers interfere with completion.

If there is no special requirement, keep the abstraction simple and clear rather than adding unnecessary adapters.

## 26. Composing Multiple Steps While Keeping Earlier Data

A common logic mistake: after thenCompose, the new stage's value is only B's result, so if C still needs A's data, you must **keep A in scope via the lambda**, use a record, or create a context object.

Example:

~~~java
CompletionStage<Receipt> receipt =
        findUserAsync(userId)
                .thenCompose(user ->
                        findCartAsync(user.id())
                                .thenCompose(cart ->
                                        chargeAsync(user, cart)));
~~~

This is an illustrative snippet. In the inner lambda, **user** remains in scope and is passed alongside **cart**. If too many variables need to be carried forward, you can group them into an immutable record:

~~~java
record CheckoutContext(User user, Cart cart) {}
~~~

With Java 17+, records help represent intermediate data clearly. Do not overuse nested lambdas to the point of unreadability; extract **method references** and small methods with clear CompletionStage return types.

### 26.1. When Is a Method Reference Cleaner Than a Lambda?

If **loadPoints(Account)** returns CompletableFuture<Integer>:

~~~java
loadAccount(21)
        .thenCompose(AccountService::loadPoints);
~~~

This is an illustrative snippet, assuming the static method has the matching signature. If the callback needs extra variables such as requestId, headers, or business rules, a lambda can be more readable:

~~~java
loadAccount(21)
        .thenCompose(account ->
                loadPointsWithContext(account, requestId));
~~~

**Do not force a method reference when it obscures intent or hides dependencies.**

## 27. Common Anti-Patterns

### 27.1. Anti-Pattern: thenApply for a Future

~~~java
CompletableFuture<CompletableFuture<Orders>> nested =
        userFuture.thenApply(user ->
                fetchOrdersAsync(user.id()));
~~~

If the caller only needs Orders, use **thenCompose**.

### 27.2. Anti-Pattern: join Inside the Mapper

~~~java
userFuture.thenApply(user ->
        fetchOrdersAsync(user.id()).join());
~~~

Blocks the thread, increases starvation risk, and diminishes the benefits of composition.

### 27.3. Anti-Pattern: Returning a Null Stage

~~~java
userFuture.thenCompose(user -> null);
~~~

The mapper must return a CompletionStage. If there is no data, use a clear contract like Optional or exceptional completion.

### 27.4. Anti-Pattern: Forgetting to Return the New Stage

~~~java
userFuture.thenCompose(user ->
        fetchOrdersAsync(user.id()));
// If the returned stage is ignored, the caller cannot track the pipeline.
~~~

**thenCompose does not mutate userFuture** into "a future containing orders". It creates a new stage; return it or store the new stage in a variable.

### 27.5. Anti-Pattern: Starting B Before A Produces Its Argument

If B depends on an ID fetched by A, creating B upfront with a temporary or hard-coded ID can run the wrong query. Place B's creation **inside the thenCompose mapper**.

### 27.6. Anti-Pattern: Thinking thenCompose Always Creates a New Thread

A non-Async mapper can run inline. Merely having thenCompose does not mean an extra executor task is being scheduled.

### 27.7. Anti-Pattern: Pushing Blocking I/O Into commonPool

The limited thread count can cause starvation under many blocking tasks. Use a genuine async API or a managed executor/resource pool.

### 27.8. Anti-Pattern: Omitting Inner Error Handling

A **try/catch around the line registering thenCompose** does not catch async errors that occur after that line returns. Attach **exceptionally/handle/exceptionallyCompose** or handle errors at the boundary.

### 27.9. Anti-Pattern: Cancelling the Composed Future and Assuming the HTTP Request Was Aborted

Cancelling completion state does not equate to stopping real I/O. Check your client API and build an explicit cancellation policy.

### 27.10. Anti-Pattern: Misusing orTimeout on a Shared Future

orTimeout completes **the receiving future itself**, which can cause other observers to receive unexpected timeouts. Consider isolating with copy() or designing timeouts at the service boundary.

### 27.11. Anti-Pattern: Turning Independent Work Into a Dependent Chain

Forcing two unrelated requests so the second is inside the first's thenCompose causes unnecessary serialization. Start them separately and use thenCombine or allOf when appropriate.

### 27.12. Anti-Pattern: Assuming Callback Order Across Multiple Dependent Stages

CompletableFuture does not promise that **all callbacks attached to the same source** run in registration order. If A must happen before B, express the relationship as an explicit stage chain.

### 27.13. Anti-Pattern: Using Thread.sleep in Tests

Tests become flaky and slow. For composition logic, use **new CompletableFuture<>**, **complete(...)**, and **completeExceptionally(...)** to drive each step deterministically.

### 27.14. Anti-Pattern: Treating Exception Messages as a Business Protocol

Exception text is an implementation detail and can change. Use well-defined exception types, error codes, or result types.

### 27.15. Anti-Pattern: Failing to Manage Executor Lifecycle

Creating an ExecutorService per request without shutting it down or bounding concurrency can overload the system.

### 27.16. Anti-Pattern: Putting Side Effects in a Callback That May Be Registered Multiple Times

If two callers build two separate thenCompose chains from one source, each chain's mapper may be invoked independently. Operations like charging or reserving must have appropriate idempotency or deduplication strategies rather than expecting CompletableFuture to enforce system-wide once-only execution.

## 28. Deterministic Testing of thenCompose

Unit tests for thenCompose should verify both **values** and **dependency ordering**, not just that the final output prints correctly.

A test suite should cover:

1. Source pending → mapper has not run yet.
2. Source completes normally → mapper is invoked.
3. Inner pending → composed remains pending.
4. Inner completes normally → composed receives result U.
5. Source fails → mapper does not run, composed fails.
6. Mapper throws → composed fails.
7. Inner fails → composed fails.
8. Recovery according to policy: fallback succeeds or fallback fails.
9. Callback returns null stage → composed fails with the appropriate error.
10. Inner completes with null payload → contract must handle explicitly.
11. thenApply causes nested future, thenCompose flattens.
12. thenComposeAsync with a controlled Executor in tests.
13. Cancellation: do not assume automatic abort of upstream/inner.
14. Timeout: do not unintentionally break a shared source.
15. Independent tasks use thenCombine and the result waits for both.
16. A dependent task only starts once upstream data is ready.
17. Do not assert thread names or log ordering not guaranteed by the API.
18. Do not use sleep to create races; control state with concrete futures.

### 28.1. Test Example Using main and AssertionError

Save as **ThenComposeDeterminismTest.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

public class ThenComposeDeterminismTest {
    static void check(String label, boolean ok) {
        if (!ok) {
            throw new AssertionError(label);
        }
        System.out.println("PASS " + label);
    }

    public static void main(String[] args) {
        CompletableFuture<Integer> source =
                new CompletableFuture<>();

        CompletableFuture<String> inner =
                new CompletableFuture<>();

        AtomicInteger calls = new AtomicInteger();

        CompletableFuture<String> result =
                source.thenCompose(id -> {
                    calls.incrementAndGet();
                    return inner;
                });

        check("mapper-not-called", calls.get() == 0);
        check("pending", !result.isDone());

        source.complete(7);

        check("mapper-called-once", calls.get() == 1);
        check("waits-inner", !result.isDone());

        inner.complete("value-7");

        check("done", result.isDone());
        check("result", "value-7".equals(result.join()));
    }
}
~~~

~~~bash
javac -encoding UTF-8 ThenComposeDeterminismTest.java
java ThenComposeDeterminismTest
~~~

**Stdout:**

~~~text
PASS mapper-not-called
PASS pending
PASS mapper-called-once
PASS waits-inner
PASS done
PASS result
~~~

This test **does not depend on timing** and requires no external libraries. It verifies the actual completion contracts of thenCompose.

### 28.2. With JUnit Jupiter

A JUnit 5 test can likewise create **new CompletableFuture<>**, then call **complete(...)** or **completeExceptionally(...)** to control state.

**You do not necessarily need Mockito to mock CompletableFuture** when a real incomplete future already lets you control results easily. Test doubles should be used where real side effects or I/O occur.

## 29. When to Extract Methods and Keep Pipelines Short?

A long pipeline can become hard to read:

~~~java
start.thenCompose(...)
     .thenCompose(...)
     .thenCompose(...)
     .thenApply(...)
     .exceptionally(...);
~~~

This is illustrative syntax, not complete code.

Consider:

- Naming each step clearly such as **findCustomerAsync**, **loadCartAsync**, **reserveInventoryAsync**, **chargeAsync**.
- Having each method return a clear **CompletionStage<T>**.
- Packaging intermediate data into an immutable record when multiple attributes must travel together.
- Placing error handlers at the right layer and reporting contextual errors.
- Defining side effects, idempotency, and rollback/compensation actions at the workflow level.

**thenCompose does not provide cross-service transactions.** An order-placement pipeline with multiple side effects does not become atomic merely by being a CompletableFuture chain. Distributed systems may require sagas, outbox, idempotency, or appropriate transactional solutions.

## 30. API Selection Table for Task Composition

| Need | Typically appropriate API |
|---|---|
| T is ready, transform synchronously to U | **thenApply** |
| T is ready, call function returning CompletionStage<U> | **thenCompose** |
| Run the dependent step's mapper via an Executor | **thenComposeAsync(..., executor)** |
| Two independent tasks needing both results | **thenCombine** |
| Many independent futures needing to wait for all | **allOf** |
| Use whichever of two results completes normally | **applyToEither** |
| Only perform an action on success, no U returned | **thenAccept** or **thenRun** |
| Turn an error into a default value | **exceptionally** |
| Handle both success and failure | **handle** |
| Only log/record metrics on final result | **whenComplete** |
| On error, invoke another fallback future | **exceptionallyCompose** (Java 12+) |
| Time out an application future | **orTimeout** (Java 9+) with mutation caveat |
| Flatten a nested CompletionStage into a flat stage | **thenCompose(Function.identity())** |
| Retrieve final result at a synchronous boundary | **join** or **get** with waiting policy |

**No single method fits every problem.** Choose based on dependency relationships, the callback's return type, and error/resource policies.

## 31. Practice Exercises

### Exercise 1 — From thenApply to thenCompose

You have:

~~~java
CompletableFuture<String> userId = findUserIdAsync();

CompletableFuture<CompletableFuture<User>> user =
        userId.thenApply(this::fetchUserAsync);
~~~

This is an illustrative snippet assuming findUserIdAsync and fetchUserAsync exist.

**Requirement:** fix it so **user** has type CompletableFuture<User>, without calling join/get inside the callback.

**Hint:** use thenCompose instead of thenApply.

### Exercise 2 — Three Dependent Steps

Functions:

~~~text
getTokenAsync()                -> CompletionStage<String>
getProfileAsync(token)         -> CompletionStage<Profile>
getPermissionsAsync(profile)   -> CompletionStage<Permissions>
~~~

Compose these into a CompletionStage<Permissions> without blocking threads. Explain why thenCombine is inappropriate when profile requires token.

### Exercise 3 — Parallel First, Dependent Later

Two independent functions **loadPriceAsync(sku)** and **loadStockAsync(sku)**; the operation **placeOrderAsync(price, stock)** needs both.

Use **thenCombine** or combine into a context, then **thenCompose** the order step. Show which style avoids unnecessary serialization.

### Exercise 4 — Error Propagation

The source future fails. Predict whether the thenCompose mapper runs and what state the resulting future has. Add a synchronous fallback using exceptionally, then an async fallback using exceptionallyCompose on Java 17+.

### Exercise 5 — Testing Completion Without Sleeping

Create incomplete source and inner futures, connected via thenCompose. Test pending state before and after source.complete; finally complete inner and verify the output. Do not use Thread.sleep.

### Exercise 6 — Cancellation

Chain source.thenCompose(...). Cancel the resulting future. Test that this must not be assumed to cancel an actual HTTP request. Design an interface allowing abort when the user closes the screen.

### Exercise 7 — Timeout

A pipeline shares a source future. Explain why calling **source.orTimeout(...)** in one branch can affect other branches; consider **source.copy().orTimeout(...)** on Java 9+ if a separate observation path is needed.

### Exercise 8 — Executor

Create an ExecutorService with two worker threads; use supplyAsync to create source and then thenComposeAsync(..., executor). Print the **final value** instead of thread names, and shut down the executor in finally.

### Exercise 9 — Null

Distinguish a mapper returning **CompletableFuture.completedFuture(null)** from a mapper returning **null**. Predict the resulting future in each case.

### Exercise 10 — API Design

A service method only needs to allow callers to compose dependent steps and should not allow callers to complete the future themselves. Propose a return type and explain.

## 32. Self-Check Questions

**Q1.** Does the thenCompose signature require the callback to return U or CompletionStage<U>?

**Q2.** If the callback returns CompletableFuture<String>, what result type does thenApply produce?

**Q3.** What result type does thenCompose with a callback returning CompletableFuture<String> produce?

**Q4.** When source has not completed yet, has the thenCompose mapper started?

**Q5.** Source completes, but inner is still pending; does the composed future have U yet?

**Q6.** Source fails; is the normal mapper called?

**Q7.** The callback throws an exception; how does the composed future handle it?

**Q8.** The inner future fails; is the failure reflected on the composed future?

**Q9.** Are thenCompose and thenComposeAsync guaranteed to run on the same thread?

**Q10.** Which mechanism does thenComposeAsync without an Executor typically use on standard CompletableFuture?

**Q11.** Is using thenCompose for two independent tasks always the best option?

**Q12.** How does thenCombine differ from thenCompose?

**Q13.** Does allOf return CompletableFuture<List<T>> directly or CompletableFuture<Void>?

**Q14.** Should you call join inside a callback to wait for dependent I/O?

**Q15.** How does exceptionally differ from exceptionallyCompose when you want to invoke a fallback future?

**Q16.** Which Java version introduced exceptionallyCompose?

**Q17.** Does orTimeout return a separate new future or the same future it was called on?

**Q18.** Does cancelling the composed future guarantee that inner/upstream are cancelled?

**Q19.** Is it valid for a thenCompose mapper to return a null CompletionStage?

**Q20.** What if the inner future completes with a null result?

**Q21.** Does CompletionStage guarantee that I/O never blocks any thread?

**Q22.** For a non-async callback, is the execution thread guaranteed to always be the main thread?

**Q23.** To measure the duration of the entire pipeline, do you need to call get/join between steps?

**Q24.** Does CompletableFuture automatically propagate ThreadLocal/MDC across every thread?

**Q25.** Does using thenCompose automatically make transactions across two services atomic?

### Answers

1. The callback must return **CompletionStage<U>** (or a subtype), not a plain U.
2. **CompletableFuture<CompletableFuture<String>>**.
3. A flattened **CompletableFuture<String>**.
4. **No**; the mapper needs T from a normally completed source.
5. **No**; the composed future tracks inner.
6. **No**; composed normally completes exceptionally.
7. **The composed future completes exceptionally** with the exception from the callback.
8. **Yes**; the composed future reflects the exceptional completion.
9. **No**; the Async variant changes the mapper's execution policy.
10. The **default async executor facility**, typically ForkJoinPool.commonPool on standard CompletableFuture.
11. **No**; independent work can use thenCombine/allOf to avoid creating unnecessary dependencies.
12. **thenCombine** waits for two existing stages and combines them; **thenCompose** creates the second stage from the first's result.
13. **CompletableFuture<Void>**; to get a List, results must be collected according to contract.
14. **No**; it can block threads and cause starvation/deadlock. Use thenCompose.
15. **exceptionally** returns a value T; **exceptionallyCompose** returns a stage T for async recovery.
16. **Java 12**.
17. **The receiving CompletableFuture itself**.
18. **No**; cancellation propagation and I/O abort must be designed separately.
19. **No**; the stage will complete exceptionally, typically with NullPointerException.
20. **It can be valid if a null payload is allowed**, though a clear contract is needed.
21. **No**; an async abstraction does not automatically turn blocking I/O into non-blocking I/O.
22. **No**; the callback may run on the thread completing the stage or another thread executing completion.
23. **No**; compose the entire pipeline and measure at the boundary with appropriate tooling.
24. **No**; explicit context propagation or framework support is required.
25. **No**; dedicated transaction, idempotency, or compensation mechanisms are required.

## 33. Summary

**thenCompose is the standard tool for composing asynchronous tasks with dependencies and flattening nested futures.** It lets you express data flowing from A to B to C without calling join/get to block threads between steps.

Rules to remember:

- **thenApply** for **T → U**, **thenCompose** for **T → CompletionStage<U>**.
- thenCompose returns **CompletableFuture<U>**, not **CompletableFuture<CompletableFuture<U>>**.
- The mapper is invoked only when source completes **normally**, and the composed future waits for the completion of the stage returned by the mapper.
- Errors from source, mapper, or inner stage can all cause the composed future to **complete exceptionally**.
- **thenComposeAsync** chooses how the mapper is scheduled; it does not automatically ensure all I/O is non-blocking.
- **thenCombine/allOf** fit independent tasks; **thenCompose** fits when the next step needs the previous step's data.
- **Do not use join/get inside callbacks to chain dependent I/O**; use join/get intentionally at boundaries.
- **exceptionally/handle/whenComplete/exceptionallyCompose** each have distinct roles; do not swallow errors unconditionally.
- **orTimeout and cancel do not automatically stop underlying work**; design timeout/cancellation, retry, and idempotency appropriately.
- Write tests with **incomplete CompletableFutures** and **complete/completeExceptionally** to verify dependency order without sleep.
- Manage Executors, context propagation, concurrency limits, and transactions at the application layer; CompletableFuture does not handle these automatically.

### Official Documentation (Modern API)

- [CompletableFuture — Oracle Java SE 26: thenCompose, thenComposeAsync, exceptional completion, cancellation, timeout, and Executor](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [CompletionStage — Oracle Java SE 26: contracts of composition methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [Executor — Oracle Java SE 26: task execution](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executor.html)
- [ExecutorService — Oracle Java SE 26: thread pool resource management and shutdown](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [ForkJoinPool — Oracle Java SE 26: commonPool and parallel work processing](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [CompletionException — Oracle Java SE 26: wrapper for exceptional completion](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionException.html)
