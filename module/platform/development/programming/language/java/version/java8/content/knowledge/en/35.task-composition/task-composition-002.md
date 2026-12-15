# thenCombine, thenAcceptBoth, and runAfterBoth in CompletableFuture (Java 8+)

> **Topic:** Task Composition. These three methods belong to `CompletionStage`/`CompletableFuture` in `java.util.concurrent`. They create a stage that depends on **two source stages**; the action is triggered when **both complete normally**. `thenCombine` produces a **new value**, `thenAcceptBoth` **uses both results** for a side effect, and `runAfterBoth` only needs to know that both succeeded **without reading their results**. All three have existed since Java 8 and still apply on modern JDKs.

## 1. Learning Objectives

You will distinguish `BiFunction`, `BiConsumer`, and `Runnable`; understand generic types and `CompletableFuture<Void>`; choose between non-Async and `Async` variants with an Executor; handle two sources completing in any order; design exception and cancellation handling properly; and compare these methods with `thenCompose`, `thenApply`, `allOf`, and the *either* family.

## 2. CompletionStage and CompletableFuture

`CompletionStage<T>` is a stage that can complete in the future with a value `T` or complete exceptionally. `CompletableFuture<T>` is the common implementation, providing `supplyAsync`, `completedFuture`, `complete`, `completeExceptionally`, `join`, and composition methods.

```java
CompletableFuture<Integer> subtotal =
        CompletableFuture.supplyAsync(() -> 120);
CompletableFuture<Integer> shipping =
        CompletableFuture.supplyAsync(() -> 30);
```

`supplyAsync` creates/schedules the source tasks. `thenCombine` and the other two methods **do not generate source data on their own**: if you only have two unfinished `new CompletableFuture<>()`, they will keep waiting until some other mechanism completes the sources.

Source states can be normal (with a value, including `null` if permitted), exceptional (exception/cancellation), or incomplete. A `CompletableFuture<Void>` that completes normally has `join() == null` because it has no meaningful output value; **that does not mean it did not run**.

## 3. Comparing the Three Methods

| Method | Callback condition | What the action receives | Callback result | Returned stage |
| --- | --- | --- | --- | --- |
| `a.thenCombine(b,fn)` | A and B succeed | `BiFunction<T,U,R>`, receives both results | Value `R` | `CompletableFuture<R>` |
| `a.thenAcceptBoth(b,action)` | A and B succeed | `BiConsumer<T,U>`, receives both results | `void` | `CompletableFuture<Void>` |
| `a.runAfterBoth(b,action)` | A and B succeed | `Runnable`, receives no results | `void` | `CompletableFuture<Void>` |

```text
Future A ──┐
           ├── BOTH complete normally ──> callback ──> Result Future
Future B ──┘
```

The order in which A and B complete is unspecified, but the first parameter of the callback always comes from the future before the dot, and the second parameter comes from `other`. The two source stages **do not need the same type**. Independent dependent callbacks also have no execution-order guarantee relative to one another.

## 4. thenCombine: Two Results Into One

Signature on `CompletionStage<T>`:

```java
<U,V> CompletionStage<V> thenCombine(
        CompletionStage<? extends U> other,
        BiFunction<? super T, ? super U, ? extends V> fn);
```

`T` is the value type from the first source, `U` from the second source, and `V` is the value type returned by the combining function.

```java
CompletableFuture<Integer> price =
        CompletableFuture.completedFuture(120);
CompletableFuture<Integer> shipping =
        CompletableFuture.completedFuture(30);

CompletableFuture<Integer> total =
        price.thenCombine(shipping, (a, b) -> a + b);

int amount = total.join(); // 150.
```

For two completed futures, the callback may execute immediately upon registration. Do **not** conclude that `thenCombine` creates a new thread by itself.

Two different source types work as well:

```java
CompletableFuture<String> customer =
        CompletableFuture.completedFuture("KH-42");
CompletableFuture<Integer> points =
        CompletableFuture.completedFuture(42);

CompletableFuture<String> message =
        customer.thenCombine(points,
                (id, p) -> id + " has " + p + " points");
// "KH-42 has 42 points".
```

Choose `thenCombine` when two independent tasks can proceed concurrently, but the next step needs both values: order + shipping fee, profile data + permissions, or price data + tax.

**Do not block too early:** instead of calling `a.join()` and `b.join()` on the request thread, create a dependent stage and return it to the caller so processing stays asynchronous. Only call `join()` at an appropriate synchronous boundary, such as a console program or unit test.

## 5. thenAcceptBoth: Consuming Two Values

Signature:

```java
<U> CompletionStage<Void> thenAcceptBoth(
        CompletionStage<? extends U> other,
        BiConsumer<? super T, ? super U> action);
```

`BiConsumer` receives both source values without returning a new result.

```java
CompletableFuture<Integer> a =
        CompletableFuture.completedFuture(120);
CompletableFuture<Integer> b =
        CompletableFuture.completedFuture(30);

AtomicReference<String> audit = new AtomicReference<>();

CompletableFuture<Void> audited = a.thenAcceptBoth(
        b, (x, y) -> audit.set("subtotal=" + x + ", shipping=" + y));

audited.join();
// audit.get() == "subtotal=120, shipping=30".
// audited.join() == null.
```

This snippet requires `import java.util.concurrent.atomic.AtomicReference;`. In real applications, the side effect might write an audit log, emit an event, or update UI/database state. You must account for retries, idempotency, transactions, and duplicate risk: just because a callback completes normally **does not** mean the entire workflow guarantees exactly-once semantics.

If you need the resulting value for a later stage, `thenCombine` is a better fit. `thenAcceptBoth` returns `Void`; do not expect `audited.join()` to return the audit object.

## 6. runAfterBoth: Without Reading Either Source's Data

Signature:

```java
CompletionStage<Void> runAfterBoth(
        CompletionStage<?> other,
        Runnable action);
```

`Runnable` takes no arguments; it is invoked only when both stages complete normally.

```java
CompletableFuture<Integer> a =
        CompletableFuture.completedFuture(120);
CompletableFuture<String> b =
        CompletableFuture.completedFuture("OK");
AtomicInteger count = new AtomicInteger();

CompletableFuture<Void> signaled =
        a.runAfterBoth(b, count::incrementAndGet);

signaled.join();
// count.get() == 1; signaled.join() == null.
```

This snippet requires `AtomicInteger`. It fits when you only need to mark that both preparation steps succeeded, without needing their values.

**Important: not a finally block.** If one source fails or is cancelled, `Runnable` does not run. `a.thenRun(r)` is also **different** from `a.runAfterBoth(b,r)`: `thenRun` depends only on A, whereas `runAfterBoth` depends on A and B.

## 7. Multiple Dependent Stages Have No Automatic Ordering

```java
CompletableFuture<Integer> sum =
        a.thenCombine(b, (x, y) -> x + y);

CompletableFuture<Void> audit =
        a.thenAcceptBoth(b, (x, y) -> {
            // Use both source values.
        });

CompletableFuture<Void> signal =
        a.runAfterBoth(b, () -> {
            // Only needs success state.
        });
```

In this snippet, `a` and `b` are assumed to be of type Integer. The three branches above all depend on A/B, yet they **do not** impose the order `sum → audit → signal`. If you need to audit the computed sum and only then emit a signal, chain the stages:

```java
CompletableFuture<Void> ordered = sum
        .thenAccept(value -> {
            // Audit the computed sum.
        })
        .thenRun(() -> {
            // Runs only after audit succeeds.
        });
```

When you want the combining function to be pure computation, keep `BiFunction` free of side effects and separate data persistence into a stage with a clear responsibility.

## 8. Non-Async and Async Variants

| Non-Async | Default Async | Async with Executor |
| --- | --- | --- |
| `thenCombine(b,fn)` | `thenCombineAsync(b,fn)` | `thenCombineAsync(b,fn,executor)` |
| `thenAcceptBoth(b,action)` | `thenAcceptBothAsync(b,action)` | `thenAcceptBothAsync(b,action,executor)` |
| `runAfterBoth(b,action)` | `runAfterBothAsync(b,action)` | `runAfterBothAsync(b,action,executor)` |

**Non-Async:** the callback may run on the thread that completes one of the sources, or another thread invoking a completion method; do not assume the callback always runs on the pipeline-creating thread.

**Async without executor:** uses the stage's default asynchronous execution facility. For standard `CompletableFuture`, the default relates to `ForkJoinPool.commonPool` (with fallback details depending on configuration/runtime). Do not assume it is the optimal pool for blocking I/O.

**Async with executor:** specifies where to schedule the callback:

```java
ExecutorService pool = Executors.newFixedThreadPool(3);
try {
    CompletableFuture<Integer> x =
            CompletableFuture.supplyAsync(() -> 120, pool);
    CompletableFuture<Integer> y =
            CompletableFuture.supplyAsync(() -> 30, pool);
    CompletableFuture<Integer> total =
            x.thenCombineAsync(y, Integer::sum, pool);
    System.out.println(total.join()); // 150.
} finally {
    pool.shutdown();
}
```

`Async` does not turn the sources themselves into parallel tasks: how the sources are created and the Executor's size determine that. For short non-blocking callbacks, the non-Async variant can be appropriate; for work needing resource isolation, pass an Executor. Avoid calling `join()` on a future that depends on **the same small thread pool currently being held**, as that easily causes starvation/deadlock.

### Thread Safety and Memory Consistency

The two sources and independent callbacks may run on different threads. Use immutable data, synchronization, or atomic types when sharing mutable state. `CompletionStage` provides happens-before guarantees from a source's action to a dependent stage after source completion, but **does not** guarantee ordering among independent callbacks. The full example waits on `allOf(...).join()` before reading `AtomicReference`/`AtomicInteger` so it does not depend on callback order.

## 9. When Only One Source Has Completed

```java
CompletableFuture<String> left = new CompletableFuture<>();
CompletableFuture<String> right = new CompletableFuture<>();

CompletableFuture<String> both =
        left.thenCombine(right, (x, y) -> x + "/" + y);

left.complete("A");
boolean completedYet = both.isDone(); // false.

right.complete("B");
String result = both.join(); // "A/B".
```

`thenCombine` **waits for both sources to succeed**. The order in which A and B complete does not swap parameter positions. If one source never completes, the dependent stage may also wait indefinitely; `thenCombine` itself provides no deadline or automatic source cancellation.

## 10. Exceptions, Cancellation, and Recovery

```java
CompletableFuture<Integer> broken = new CompletableFuture<>();
CompletableFuture<Integer> ok =
        CompletableFuture.completedFuture(7);

CompletableFuture<Integer> combined =
        broken.thenCombine(ok, Integer::sum);

broken.completeExceptionally(
        new IllegalStateException("source failed"));
// combined completes exceptionally; BiFunction does not run.
```

With an exceptionally completed source, the callbacks of `thenCombine`, `thenAcceptBoth`, and `runAfterBoth` do not run; the dependent stage also undergoes exceptional completion according to the API rules. Do not treat `runAfterBoth` as cleanup that is always invoked.

**Recovery after combining:**

```java
CompletableFuture<Integer> recovered =
        combined.exceptionally(error -> -1);
// recovered.join() == -1 if combined fails.
```

`exceptionally` provides a replacement value on the error branch; `handle((value,error)->...)` can handle both success and failure; `whenComplete((value,error)->...)` is meant for observation/tracing for both states, typically forwarding the original result/error if the callback itself does not fail.

**Recovery before combining** produces different behavior: each source is replaced with a fallback so the combining callback can still run. Do not default a broken price/order to 0 if that produces an invalid business result.

```java
CompletableFuture<Integer> safeA =
        a.exceptionally(error -> 0);
CompletableFuture<Integer> safeB =
        b.exceptionally(error -> 0);

CompletableFuture<Integer> value =
        safeA.thenCombine(safeB, Integer::sum);
```

In this snippet, `a` and `b` are assumed to be `CompletableFuture<Integer>`. Fallback 0 is only an illustration of the mechanism, **not a recommendation for handling money**.

**Do not assume automatic fail-fast:** when one source fails while the other is still running, do not assume the other source is cancelled or that the dependent stage immediately terminates at the exact moment you expect. Manage timeouts, cancellation, and resources explicitly. `join()` can throw `CompletionException` (or `CancellationException` for cancellation); `get()` throws checked `InterruptedException`/`ExecutionException`. Both `join` and `get` are blocking. Timeout utilities like `orTimeout` were added after Java 8, so Java 8-compatible code does not use them.

## 11. Comparison with thenCompose, allOf, and the either Family

| API | Meaning |
| --- | --- |
| `thenApply` | Transform an already-available value |
| `thenCompose` | Result of A creates a stage B dependent on A |
| `thenCombine` | Combine two independent sources to produce a value |
| `thenAcceptBoth` | Consume data from two sources |
| `runAfterBoth` | Run when both sources succeed, without reading data |
| `CompletableFuture.allOf` | Wait for multiple futures, **does not merge data automatically** |
| `applyToEither` / `acceptEither` / `runAfterEither` | Run when **either** source completes normally |

`thenCompose` fits if B needs an ID from A:

```java
CompletableFuture<String> id =
        CompletableFuture.completedFuture("U42");
CompletableFuture<String> profile = id.thenCompose(x ->
        CompletableFuture.completedFuture("profile-for-" + x));
```

`allOf` returns `CompletableFuture<Void>`, not a tuple or list of results:

```java
CompletableFuture<Integer> x =
        CompletableFuture.completedFuture(120);
CompletableFuture<Integer> y =
        CompletableFuture.completedFuture(30);
CompletableFuture.allOf(x, y).join();
int total = x.join() + y.join(); // 150.
```

For **two** values to aggregate into one, `thenCombine` expresses intent more directly. For many tasks needing a completion barrier, `allOf` makes more sense. If you only need the first successful source, choose the *either* family, not the *both* family.

## 12. Complete Java 8 Program

Create **`CombineStagesDemo.java`**. The program exercises both non-Async and Async variants, verifies one source completing first, and confirms none of the three actions runs when a source fails. Callbacks only update atomic variables; output lines are printed **after join** so stdout does not depend on scheduling order.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class CombineStagesDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            CompletableFuture<Integer> subtotal =
                    CompletableFuture.supplyAsync(() -> 120, executor);
            CompletableFuture<Integer> shipping =
                    CompletableFuture.supplyAsync(() -> 30, executor);

            CompletableFuture<Integer> total = subtotal.thenCombine(
                    shipping, (a, b) -> a + b);

            AtomicReference<String> note = new AtomicReference<>();
            CompletableFuture<Void> accepted = subtotal.thenAcceptBoth(
                    shipping, (a, b) -> note.set("subtotal=" + a + ", shipping=" + b));

            AtomicInteger signalCount = new AtomicInteger();
            CompletableFuture<Void> signaled = subtotal.runAfterBoth(
                    shipping, signalCount::incrementAndGet);

            CompletableFuture<String> asyncTotal =
                    subtotal.thenCombineAsync(shipping,
                            (a, b) -> "sum=" + (a + b), executor);

            AtomicReference<String> asyncNote = new AtomicReference<>();
            CompletableFuture<Void> asyncAccepted =
                    subtotal.thenAcceptBothAsync(shipping,
                            (a, b) -> asyncNote.set(a + "+" + b), executor);

            AtomicInteger asyncCount = new AtomicInteger();
            CompletableFuture<Void> asyncSignaled =
                    subtotal.runAfterBothAsync(shipping,
                            asyncCount::incrementAndGet, executor);

            CompletableFuture.allOf(total, accepted, signaled,
                    asyncTotal, asyncAccepted, asyncSignaled).join();

            System.out.println("thenCombine: " + total.join());
            System.out.println("thenAcceptBoth: " + note.get()
                    + " | result=" + accepted.join());
            System.out.println("runAfterBoth: " + signalCount.get()
                    + " | result=" + signaled.join());
            System.out.println("thenCombineAsync: " + asyncTotal.join());
            System.out.println("thenAcceptBothAsync: " + asyncNote.get());
            System.out.println("runAfterBothAsync: " + asyncCount.get());

            CompletableFuture<String> first = new CompletableFuture<>();
            CompletableFuture<String> second = new CompletableFuture<>();
            AtomicInteger combineCalls = new AtomicInteger();
            CompletableFuture<String> combined = first.thenCombine(
                    second, (x, y) -> {
                        combineCalls.incrementAndGet();
                        return x + "/" + y;
                    });
            first.complete("A");
            boolean beforeSecond = combined.isDone();
            second.complete("B");
            System.out.println("After only first completed: " + beforeSecond);
            System.out.println("After both completed: " + combined.join()
                    + " | calls=" + combineCalls.get());

            CompletableFuture<Integer> broken = new CompletableFuture<>();
            CompletableFuture<Integer> ok = CompletableFuture.completedFuture(7);
            AtomicBoolean mergeRan = new AtomicBoolean();
            AtomicBoolean acceptRan = new AtomicBoolean();
            AtomicBoolean runRan = new AtomicBoolean();
            CompletableFuture<Integer> failedMerge = broken.thenCombine(
                    ok, (a, b) -> {
                        mergeRan.set(true);
                        return a + b;
                    });
            CompletableFuture<Void> failedAccept = broken.thenAcceptBoth(
                    ok, (a, b) -> acceptRan.set(true));
            CompletableFuture<Void> failedRun = broken.runAfterBoth(
                    ok, () -> runRan.set(true));

            broken.completeExceptionally(new IllegalStateException("source failed"));
            int recovered = failedMerge.exceptionally(ex -> -1).join();
            String failureType;
            try {
                failedMerge.join();
                failureType = "none";
            } catch (CompletionException ex) {
                failureType = ex.getCause().getClass().getSimpleName();
            }
            boolean allFailed = failedMerge.isCompletedExceptionally()
                    && failedAccept.isCompletedExceptionally()
                    && failedRun.isCompletedExceptionally();

            System.out.println("Failed combined fallback: " + recovered);
            System.out.println("Failure cause: " + failureType);
            System.out.println("Both-dependent actions ran on failure: "
                    + mergeRan.get() + "/" + acceptRan.get() + "/" + runRan.get());
            System.out.println("All dependents exceptional: " + allFailed);

            if (total.join() != 150
                    || !note.get().equals("subtotal=120, shipping=30")
                    || accepted.join() != null
                    || signaled.join() != null
                    || signalCount.get() != 1
                    || !asyncTotal.join().equals("sum=150")
                    || !asyncNote.get().equals("120+30")
                    || asyncCount.get() != 1
                    || beforeSecond
                    || !combined.join().equals("A/B")
                    || combineCalls.get() != 1
                    || recovered != -1
                    || !failureType.equals("IllegalStateException")
                    || mergeRan.get() || acceptRan.get() || runRan.get()
                    || !allFailed) {
                throw new AssertionError("Combine stages demo mismatch");
            }
            System.out.println("Checks passed.");
        } finally {
            executor.shutdown();
        }
    }
}
```

Compile on JDK 17+ targeting the Java 8 API (or with JDK 8's `javac`):

```bash
javac --release 8 CombineStagesDemo.java
java CombineStagesDemo
```

**Stdout verified on OpenJDK 24:**

```text
thenCombine: 150
thenAcceptBoth: subtotal=120, shipping=30 | result=null
runAfterBoth: 1 | result=null
thenCombineAsync: sum=150
thenAcceptBothAsync: 120+30
runAfterBothAsync: 1
After only first completed: false
After both completed: A/B | calls=1
Failed combined fallback: -1
Failure cause: IllegalStateException
Both-dependent actions ran on failure: false/false/false
All dependents exceptional: true
Checks passed.
```

Meaning: `thenCombine` returns the sum 150, `thenAcceptBoth` records the audit string while its `Void` stage result is null, and `runAfterBoth` increments the counter while also returning Void. The Async variants use the specified executor. Creating two futures manually proves that when only the first completes, the dependent is not done yet. When one source fails, none of the three actions is invoked and the dependent stages complete exceptionally; `exceptionally` supplies the fallback -1. The pool is shut down in `finally`.

## 13. Common Mistakes

| Mistake | Problem | How to handle |
| --- | --- | --- |
| Thinking `thenCombine` starts both sources | It only registers the dependency | Create/complete sources separately |
| Thinking one source finishing runs the callback | **Both sources must succeed** | Test completion of each source |
| Using `thenAcceptBoth` and expecting a value from `join` | Stage is `Void` | Use `thenCombine` if data is needed |
| Using `runAfterBoth` like finally | Does not run when a source fails | `whenComplete`/`handle` or a properly scoped finally |
| Registering three branches and assuming callback order | No ordering guarantee | Chain stages sequentially |
| Assuming non-Async always runs on main | May run on the source-completing thread | Do not rely on thread names |
| Assuming Async always uses a separate thread | Depends on the executor | Choose pool based on workload |
| Blocking `join` deep inside a small executor | Risk of starvation or deadlock | Use composition, wait at boundaries |
| Assuming source failure auto-cancels the other task | Not guaranteed | Design cancellation/lifecycle explicitly |
| Using 0 as a money fallback when an API fails | Corrupts monetary amounts | Use an approved recovery policy |
| Callback writing DB/events without idempotency | Can duplicate on workflow retries | Control side effects |
| Forgetting to shut down ExecutorService | Thread/resource leak | Manage executor lifecycle |
| Assuming `allOf` returns a list of results | Returns a `Void` stage | Combine or extract concrete results |

## 14. Exercises with Answers

**1.** Combine futures 8 and 5 into 13? — `a.thenCombine(b,Integer::sum)`.

**2.** Given a name future and an age future, produce an introduction string? — `name.thenCombine(age,(n,a)->n+" "+a)`.

**3.** Need to audit two values without returning a result? — `thenAcceptBoth`, returning `CompletableFuture<Void>`.

**4.** Need to signal "two steps completed" without reading their data? — `runAfterBoth`, though only when both succeed.

**5.** A succeeds, B fails; does `runAfterBoth` run? — No.

**6.** A finishes first and B is not done yet; does `thenCombine` complete? — Not yet.

**7.** Want the callback to use a custom executor? — `thenCombineAsync(other,fn,executor)` and the corresponding Async variants.

**8.** B needs an ID produced by A before calling an API? — `thenCompose`, not the two independent sources of `thenCombine`.

**9.** Have 10 futures and want to wait for all without merging values? — `CompletableFuture.allOf(...)`.

**10.** Is `CompletableFuture<Void>.join()` returning null an error? — No, that is the normal successful result of a Void stage.

## 15. Authoritative Documentation That Still Applies

- [Oracle Java SE 27 — CompletionStage](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html): exact signatures, both-normal completion, Async variants, happens-before, and both/either relationships.
- [Oracle Java SE 27 — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `supplyAsync`, `join`, `allOf`, exceptions, and callback execution.
- [Oracle Java SE 27 — Executor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executor.html) and [ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): where actions run and thread pool management.
- [Oracle Java SE 8 — CompletionStage](https://docs.oracle.com/en/java/javase/8/docs/api/java.base/java/util/concurrent/CompletionStage.html): reference for APIs since Java 8.

**Conclusion:** When **both sources succeed**, use `thenCombine` to produce a result, `thenAcceptBoth` to consume both results for a side effect, and `runAfterBoth` when you only need the event that both finished. All three **do not run their action when a source fails**, and do not automatically guarantee callback ordering, cancellation, or parallel execution; combine them with an Executor, recovery, and proper dependency design according to your requirements.
