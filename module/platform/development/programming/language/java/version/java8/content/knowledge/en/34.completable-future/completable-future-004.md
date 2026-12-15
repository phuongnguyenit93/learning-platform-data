# CompletableFuture: thenApply, thenAccept, and thenRun (Java 8+)

## 1. Three Methods, Three Roles in an Asynchronous Pipeline

In a Java application, you might have a task that returns a customer name, then want to normalize that name, send the name to a component that records the result, and finally emit a signal indicating the sequence of operations is finished.

**CompletableFuture** lets you describe dependent steps using callbacks, rather than calling one task, waiting for it to finish, and then writing the statement for the next task.

Three core methods:

- **thenApply**: receives the result of the previous stage, **transforms it into another value**, and creates a stage with the new result type.
- **thenAccept**: receives the result of the previous stage to **consume it or perform a side effect**, without **producing a return value**.
- **thenRun**: **does not receive the result of the previous stage**, simply running an action after the previous stage completes normally; also produces no return value.

Short example:

~~~java
CompletableFuture<String> name =
        CompletableFuture.completedFuture("  lan  ");

CompletableFuture<String> normalized =
        name.thenApply(String::trim);

CompletableFuture<Void> displayed =
        normalized.thenAccept(System.out::println);

CompletableFuture<Void> done =
        displayed.thenRun(() -> System.out.println("Done"));

done.join();
~~~

This is an illustrative snippet **inside a method** with `java.util.concurrent.CompletableFuture` imported. With this input, the program prints the trimmed name **lan**, then **Done**.

**Core takeaway:** the chain **thenApply → thenAccept → thenRun** states that each later step depends on the previous one, but does not mean all stages always run on new threads. Differences regarding threads and Async variants are explained in later sections.

All three methods have existed since Java 8 and remain present in current Java SE. This article only uses supported APIs.

## 2. Mental Model: CompletableFuture<T> Is a Stage with a Result

**CompletableFuture<T>** is both a Future that can be completed and a **CompletionStage<T>** that allows creating dependent stages.

- **T** is the result type when the stage completes normally.
- A stage can be **pending**, **normally completed** (including a null result), or **exceptionally completed**.
- When a source stage completes normally, registered **then...** methods get a chance to run.
- Each call to **thenApply/thenAccept/thenRun** returns **a new dependent stage**. It does not merely execute a statement and discard the result; the new stage also carries completion status or callback errors.

A mental picture:

~~~text
CompletableFuture<T> (source)
       |
       +-- thenApply(Function<T,U>) ---> CompletableFuture<U>
       |
       +-- thenAccept(Consumer<T>) ----> CompletableFuture<Void>
       |
       +-- thenRun(Runnable) ----------> CompletableFuture<Void>
~~~

The three branches in the diagram represent **three independent calls on the same source**. When strict ordering is needed, you must **chain** from the stage returned by the preceding step, rather than registering three branches and assuming they run in source-code order.

A **Void** stage is still meaningful: it represents **the completion or failure of work**, even though it holds no business result.

## 3. Exact Comparison Table: Function, Consumer, Runnable

| Method | What does callback receive? | What does callback return? | Returned stage type | When to use? |
| --- | --- | --- | --- | --- |
| **thenApply(fn)** | Value T | A value U | **CompletableFuture<U>** | Transformation, calculation, normalization, building DTOs |
| **thenAccept(action)** | Value T | No value (void) | **CompletableFuture<Void>** | Displaying, updating state, sending data to a sink |
| **thenRun(action)** | Does not receive value T | No value (void) | **CompletableFuture<Void>** | Signal or follow-up action after stage success |

Conceptual signatures, on a source object **CompletableFuture<T>**:

~~~java
<U> CompletableFuture<U> thenApply(
        Function<? super T, ? extends U> fn);

CompletableFuture<Void> thenAccept(
        Consumer<? super T> action);

CompletableFuture<Void> thenRun(
        Runnable action);
~~~

These are **API signatures to read and understand**, not methods you can redeclare outside CompletableFuture.

The callback types belong to **java.util.function**:

- **Function<T,U>** has method **U apply(T value)**.
- **Consumer<T>** has method **void accept(T value)**.
- **Runnable** has method **void run()** (java.lang.Runnable).

**Mnemonic:** Apply = **transform**, Accept = **take and act**, Run = **run without receiving data**.

## 4. thenApply: Transforming a Value and Keeping Downstream Data

Suppose a future returns a string with spaces:

~~~java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("  java 8  ");

CompletableFuture<String> trimmed =
        source.thenApply(String::trim);

CompletableFuture<Integer> length =
        trimmed.thenApply(String::length);
~~~

We get a chain of types:

~~~text
CompletableFuture<String>  "  java 8  "
             |
             + thenApply(trim)
             v
CompletableFuture<String>  "java 8"
             |
             + thenApply(length)
             v
CompletableFuture<Integer>  6
~~~

**thenApply** takes a value T and returns U; T and U can be the same or different. In the first step, String → String; then String → Integer.

**thenApply does not mutate the original stage.** Source still represents the original string. The `trimmed` and `length` stages are separate result stages that can be passed to other parts of the program.

**No need to call join between each thenApply.** Calling join prematurely can block the calling thread, losing asynchronous coordination benefits. Usually you should **return the final stage** up to the caller and wait at a boundary only when truly necessary.

### When should you prefer thenApply?

- Normalizing an existing value: trim, uppercase, mapping names to codes.
- Converting objects: from service data to a DTO.
- Performing small CPU calculations from the previous result.
- Parsing or validating the previous task's result and returning a new value. If the callback throws an exception, the dependent stage completes exceptionally.

Write functions that are **clear and low on side effects** when possible; this is easier to test and compose into pipelines.

## 5. thenAccept: Consuming a Result Without Returning a New Value

~~~java
CompletableFuture<Integer> count =
        CompletableFuture.completedFuture(6);

CompletableFuture<Void> logged =
        count.thenAccept(n ->
                System.out.println("Count: " + n));

logged.join();
~~~

**thenAccept** is a **Consumer<T>**: it receives n = 6 and runs the action, but returns no U to later stages.

**Do not write:**

~~~java
// Does not compile: thenAccept returns CompletableFuture<Void>,
// not CompletableFuture<Integer>.
// CompletableFuture<Integer> wrong =
//         count.thenAccept(n -> System.out.println(n));
~~~

If you want to **print and still preserve the result** in a pipeline, you can use **whenComplete** to observe, or a `thenApply` that returns the value if business rules permit. However, when only performing a side effect after receiving a result, **thenAccept** expresses the intent most clearly.

**Note:** after thenAccept, the returned stage carries **Void**, so any subsequent **thenApply** callback will receive **null** (if the stage completed normally). It no longer automatically receives the original T result. If the next step needs T, attach to the earlier stage or redesign the pipeline.

### Side effects and reliability

A Consumer logging, sending email, writing to a database, or updating UI can throw an exception. When that happens, **the stage returned by thenAccept completes exceptionally**. Never assume “a side-effect operation has no return value so errors don't matter.”

If the side effect communicates with an external system (sending email, payment), you need **timeouts, controlled retries, idempotency**, and an appropriate executor. CompletableFuture provides composition mechanics, not a guarantee that side effects happen once in every distributed environment.

## 6. thenRun: Receiving No Value, Running Only After Parent Stage Succeeds

~~~java
CompletableFuture<String> source =
        CompletableFuture.completedFuture("ready");

CompletableFuture<Void> done =
        source.thenRun(() ->
                System.out.println("Previous stage succeeded"));

done.join();
~~~

**Runnable takes no parameters**. thenRun does not receive `"ready"` even though it depends on `source` completing. This is useful when work only needs to know **the previous step succeeded**, such as emitting a signal, flipping a status flag, or releasing a workflow step under an appropriate policy.

**Important:** **thenRun is NOT finally**. It **does not run** if the parent stage completes exceptionally or is cancelled; in that case, the `thenRun` stage completes exceptionally. If you need logic inspecting the outcome on both success and failure, see **whenComplete** or **handle**.

Do not try to read the source's result by writing:

~~~java
// Does not compile: Runnable takes no parameters.
// source.thenRun(value -> System.out.println(value));
~~~

If you need the result, choose **thenAccept** or **thenApply**.

## 7. Chaining and Branching Have Two Different Semantics

### Chaining: guaranteeing ordered dependency

~~~java
CompletableFuture<Void> done =
        CompletableFuture.completedFuture("alice")
            .thenApply(String::toUpperCase)
            .thenAccept(System.out::println)
            .thenRun(() -> System.out.println("Completed"));

done.join();
~~~

Here **thenRun** waits for the preceding **thenAccept** stage to complete normally, not just the initial source. If the Consumer throws an exception, `thenRun` is skipped and the `done` stage reports an error.

### Branching: no guarantee which callback arrives first

~~~java
CompletableFuture<String> source = new CompletableFuture<>();

CompletableFuture<Void> audit =
        source.thenAccept(value -> auditValue(value));

CompletableFuture<Void> metrics =
        source.thenRun(() -> incrementMetric());

source.complete("ok");
~~~

This is **illustrative code**: `auditValue` and `incrementMetric` are hypothetical application methods not defined here.

Both callbacks **depend on source**, yet there is **no ordering contract** just because `audit` was registered before `metrics`. Do not use the order of registration lines to infer side-effect order.

If you need to guarantee `metrics` runs **after audit**, use **audit.thenRun(...)**. If you only need both to complete, you can use **CompletableFuture.allOf(audit, metrics)** to create a stage waiting for both, though the order between audit and metrics is still not enforced by `allOf`.

**A useful rule of thumb:** real dependency → chain; independent work → branch, then coordinate with a combining stage when truly needed.

## 8. Complete Java 17 Example: Value, Consumption, Signal, and Errors

Create the file **ThreeContinuationsDemo.java**:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Locale;

public class ThreeContinuationsDemo {
    public static void main(String[] args) {
        CompletableFuture<String> source =
                CompletableFuture.completedFuture("  java 8  ");
        CompletableFuture<String> normalized =
                source.thenApply(String::trim)
                      .thenApply(text -> text.toUpperCase(Locale.ROOT));
        CompletableFuture<Integer> length =
                normalized.thenApply(String::length);
        CompletableFuture<Void> accepted =
                length.thenAccept(n ->
                        System.out.println("accepted length: " + n));
        CompletableFuture<Void> finished =
                accepted.thenRun(() ->
                        System.out.println("audit completed"));

        finished.join();
        System.out.println("normalized: " + normalized.join());
        System.out.println("length: " + length.join());
        System.out.println("accept result: " + accepted.join());
        System.out.println("run result: " + finished.join());

        CompletableFuture<String> nullable =
                CompletableFuture.completedFuture(null);
        System.out.println("null handled: " +
                nullable.thenApply(s -> s == null ? "missing" : s).join());

        CompletableFuture<Integer> broken = new CompletableFuture<>();
        AtomicInteger callbackRuns = new AtomicInteger();
        CompletableFuture<Integer> mapped =
                broken.thenApply(x -> {
                    callbackRuns.incrementAndGet();
                    return x + 1;
                });
        CompletableFuture<Void> consumed =
                broken.thenAccept(x -> callbackRuns.incrementAndGet());
        CompletableFuture<Void> signaled =
                broken.thenRun(callbackRuns::incrementAndGet);
        broken.completeExceptionally(new IllegalArgumentException("bad-input"));

        System.out.println("callbacks after failure: " + callbackRuns.get());
        System.out.println("mapped exceptional: " + mapped.isCompletedExceptionally());
        System.out.println("consumed exceptional: " + consumed.isCompletedExceptionally());
        System.out.println("signaled exceptional: " + signaled.isCompletedExceptionally());
        System.out.println("recovered: " + mapped.exceptionally(ex -> -1).join());

        CompletableFuture<Integer> completed =
                CompletableFuture.completedFuture(7);
        CompletableFuture<CompletableFuture<Integer>> nested =
                completed.thenApply(n ->
                        CompletableFuture.completedFuture(n * 3));
        CompletableFuture<Integer> flat =
                completed.thenCompose(n ->
                        CompletableFuture.completedFuture(n * 3));
        System.out.println("nested result: " + nested.join().join());
        System.out.println("flat result: " + flat.join());
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac ThreeContinuationsDemo.java
java ThreeContinuationsDemo
~~~

**Run and verified stdout:**

~~~text
accepted length: 6
audit completed
normalized: JAVA 8
length: 6
accept result: null
run result: null
null handled: missing
callbacks after failure: 0
mapped exceptional: true
consumed exceptional: true
signaled exceptional: true
recovered: -1
nested result: 21
flat result: 21
~~~

### Reading the output

- **thenApply** transforms the string to **JAVA 8**, then computes length = 6.
- **thenAccept** receives 6 and prints it; returns a **Void** stage.
- **thenRun** runs after `accepted`, printing the **audit completed** signal; also returns a **Void** stage.
- **`join()` of CompletableFuture<Void>** returns **null** on normal completion. This does not mean “stage not finished.”
- A source is permitted to complete normally with a **null result**. In the example, the Function explicitly turns null into the string **missing**.
- When the **broken** source completes exceptionally, all three direct callbacks are skipped. Hence `AtomicInteger` stays 0 and all three dependent stages report exceptional completion.
- **exceptionally(ex -> -1)** creates a recovery stage yielding -1 without rewriting the source's error outcome.
- **thenApply** with a function returning `CompletableFuture` produces a nested future; **thenCompose** is used when you need to “flatten” the stage of a follow-up task.

The example intentionally uses **completedFuture** for deterministic testing rather than relying on random timing/threads. In real applications, sources may come from `supplyAsync`, an async HTTP client, or another `CompletionStage` producer.

## 9. Why Do thenAccept and thenRun Return CompletableFuture<Void>?

**Void** here states that **there is no output data value**; it does not mean you cannot wait on it or check for errors.

~~~java
CompletableFuture<Void> stage =
        CompletableFuture.completedFuture(10)
            .thenAccept(System.out::println);

stage.join(); // Normal completion: returns null.
~~~

This stage can still:

- Complete normally after the Consumer finishes.
- Complete exceptionally if the Consumer throws an exception or the source fails.
- Serve as the source for a subsequent **thenRun**.
- Be passed into **CompletableFuture.allOf(...)** to coordinate completion.
- Be returned from a service as **CompletionStage<Void>** to signal “work completed.”

**Distinguish from thenApply returning null:**

~~~java
CompletableFuture<String> nullableResult =
        CompletableFuture.completedFuture("x")
            .thenApply(value -> null);
~~~

This is still **CompletableFuture<String>** by type inference/context, though its normal result can be null. By contrast, thenAccept/thenRun are statically typed as **CompletableFuture<Void>**, with no business result to pass onward.

**If the next step needs T**, do not pick `thenAccept` thinking it will “pass T forward.” Consuming a value and passing a value on are two different roles.

## 10. Normal Completion and Exceptional Completion

**thenApply, thenAccept, and thenRun** are triggered when the parent stage **completes normally**. If the parent ends with an error:

- The Function/Consumer/Runnable of these methods **is not invoked**.
- The dependent stage **completes exceptionally** per CompletionStage error propagation rules.
- If the callback itself throws an exception, the stage created by that callback also completes exceptionally.
- Calling `join` on a failed stage may throw **CompletionException**. With `get`, callers may encounter **ExecutionException** per the Future contract.

Error handling example:

~~~java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("not-a-number")
            .thenApply(Integer::parseInt)
            .exceptionally(error -> -1);

System.out.println(result.join()); // -1
~~~

Here **Integer.parseInt** throws `NumberFormatException`. That causes the conversion stage to complete exceptionally; **exceptionally** handles it and returns the fallback value -1.

**Do not place thenRun to “clean up regardless of success or failure”**:

~~~java
// Unsuitable if it must run even when source fails:
source.thenRun(() -> cleanup());
~~~

That is illustrative code depending on the application's `source` variable and `cleanup` method. To observe both success and failure, consider **whenComplete((value,error) -> {...})**. For resources that must be closed, still manage resource lifecycles appropriately rather than assuming `whenComplete` equates to every `finally` behavior in `try-with-resources`.

## 11. thenApply, thenAccept, thenRun Are Not Error Handlers

These three callbacks **belong solely to the success path**. Java provides current methods for error branches and observation:

| API | When it runs | Result |
| --- | --- | --- |
| **exceptionally(fn)** | When stage completes exceptionally | Returns fallback value of same type T |
| **handle((v,e) -> ...)** | When stage completes normally or exceptionally | Can produce a new value U |
| **whenComplete((v,e) -> ...)** | When stage completes normally or exceptionally | Observes side effects, typically preserves source result/state |
| **thenApply(fn)** | Only on normal completion | Transforms T to U |
| **thenAccept(action)** | Only on normal completion | Consumes T |
| **thenRun(action)** | Only on normal completion | Runnable without receiving T |

Example:

~~~java
CompletableFuture<String> safe =
        CompletableFuture.completedFuture("7")
            .thenApply(Integer::parseInt)
            .handle((value, error) ->
                    error == null ? "OK:" + value : "FAILED");

System.out.println(safe.join()); // OK:7
~~~

**handle** takes two parameters to inspect either the value or the exception. **whenComplete** also receives both value/exception without intending to transform the result; if the action inside `whenComplete` itself throws an error, exception combination rules under the API contract must be accounted for.

**Placement order matters:** placing **exceptionally** before a `thenApply` can recover earlier errors, causing `thenApply` to run with the fallback value. Placing `exceptionally` after transformation steps handles errors from those steps as well.

## 12. thenRun Differs from runAsync, thenApply Differs from supplyAsync

Two commonly confused method families:

| Method | Creates a stage starting work? | Depends on another stage? | Output |
| --- | --- | --- | --- |
| **CompletableFuture.supplyAsync(supplier)** | Initiates a result-producing task | Needs no prior stage | CompletableFuture<U> |
| **CompletableFuture.runAsync(runnable)** | Initiates a result-free task | Needs no prior stage | CompletableFuture<Void> |
| **source.thenApply(fn)** | Registers dependent step | Yes | CompletableFuture<U> |
| **source.thenAccept(action)** | Registers dependent step | Yes | CompletableFuture<Void> |
| **source.thenRun(action)** | Registers dependent step | Yes | CompletableFuture<Void> |

**runAsync** is a **static** method creating a stage that starts a Runnable. **thenRun** is an **instance** method registering a Runnable that runs only after the source stage completes normally.

Example:

~~~java
CompletableFuture<String> load =
        CompletableFuture.supplyAsync(() -> "data");

CompletableFuture<String> uppercase =
        load.thenApply(String::toUpperCase);

CompletableFuture<Void> done =
        uppercase.thenAccept(System.out::println);
~~~

**Do not conclude the entire pipeline runs asynchronously just because a method name has `then`.** Only the source here was created via `supplyAsync`; non-async callbacks have their own execution rules. Inspect executors and stage characteristics to know which thread executes an action.

## 13. Non-Async: No Guarantee of a New Thread

**thenApply**, **thenAccept**, and **thenRun** have no `Async` suffix.

For a standard **CompletableFuture**, Oracle documentation specifies that a non-async callback may be executed by the **thread completing the previous stage**, or by a thread performing a related completion action. When the stage is already completed at registration time, the callback may execute immediately in the registering context. **There is no guarantee every callback is handed off to a new thread.**

Consequently:

- Do not casually put **long-blocking work, blocking I/O, or heavy computation** into non-async callbacks of stages completed on critical threads.
- Never rely on thread names observed in a single run as a program contract.
- Small, fast non-async callbacks are usually well suited for simple transformation steps.
- If execution environment control is needed, use **thenApplyAsync/thenAcceptAsync/thenRunAsync** with a supplied and explicitly managed Executor.

**Using CompletableFuture does not turn blocking calls into non-blocking ones.** For example, calling synchronous I/O inside `thenApply` can still block the thread executing the callback.

## 14. Three Async Variants and Choosing an Executor

Each method has **Async** variants:

~~~java
stage.thenApplyAsync(fn);
stage.thenApplyAsync(fn, executor);

stage.thenAcceptAsync(action);
stage.thenAcceptAsync(action, executor);

stage.thenRunAsync(task);
stage.thenRunAsync(task, executor);
~~~

These are **illustrative call signatures**: `stage`/`fn`/`action`/`task`/`executor` are provided by the application with matching types.

With a **default CompletableFuture**, Async overloads without an Executor generally use **ForkJoinPool.commonPool()** (or the JDK-defined fallback when the common pool lacks parallelism). Java documentation allows subclasses to alter the default Async execution facility.

**Async does not promise a fresh thread per callback**, nor does it promise immediate execution. It simply specifies asynchronous scheduling. The executor may reuse threads or queue tasks; completion order across independent branches is not guaranteed.

**The Executor overload** is the right choice for controlling resources, isolating workloads, and easier observability.

~~~java
ExecutorService executor =
        Executors.newFixedThreadPool(4);

try {
    CompletableFuture<String> stage =
            CompletableFuture.completedFuture("abc");

    CompletableFuture<Integer> computed =
            stage.thenApplyAsync(String::length, executor);

    System.out.println(computed.join()); // 3
} finally {
    executor.shutdown();
}
~~~

**Resource management note:** `ExecutorService` must be closed/terminated properly after tasks complete. Do not shut down early if downstream callbacks still need the executor. Standard `FixedThreadPool` uses a queue that can accumulate many tasks; under heavy load, configure backpressure/task limits rather than treating a 4-thread executor as bounding waiting tasks as well.

## 15. Java 17 Program: Explicit Async with a Dedicated Executor

Create the file **ThreeContinuationsAsyncDemo.java**:

~~~java
import java.util.Locale;
import java.util.concurrent.*;

public class ThreeContinuationsAsyncDemo {
    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newSingleThreadExecutor(task ->
                        new Thread(task, "pipeline-worker"));
        try {
            CompletableFuture<String> source =
                    CompletableFuture.completedFuture("order-7");

            CompletableFuture<String> transformed =
                    source.thenApplyAsync(value -> {
                        System.out.println("apply thread: "
                                + Thread.currentThread().getName());
                        return value.toUpperCase(Locale.ROOT);
                    }, executor);
            CompletableFuture<Void> consumed =
                    transformed.thenAcceptAsync(value ->
                            System.out.println("accept: " + value
                                    + " thread: "
                                    + Thread.currentThread().getName()),
                            executor);
            CompletableFuture<Void> done =
                    consumed.thenRunAsync(() ->
                            System.out.println("run thread: "
                                    + Thread.currentThread().getName()),
                            executor);
            done.join();
            System.out.println("transformed: " + transformed.join());
            System.out.println("consumed result: " + consumed.join());
            System.out.println("done result: " + done.join());
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac ThreeContinuationsAsyncDemo.java
java ThreeContinuationsAsyncDemo
~~~

**Run and verified stdout:**

~~~text
apply thread: pipeline-worker
accept: ORDER-7 thread: pipeline-worker
run thread: pipeline-worker
transformed: ORDER-7
consumed result: null
done result: null
~~~

**Explanation:**

- **Dedicated executor** creates a worker named `pipeline-worker` for convenient demonstration here.
- All three callbacks are Async and use this executor; they execute **in a dependency chain**, not allowed to run freely in parallel.
- Because a single-thread executor and a join on the last stage are used, output is deterministic: apply → accept → run, followed by result lines.
- **thenRunAsync** here follows the **consumed** stage, not `source`; thus it is guaranteed not to run before the Consumer.
- **`join` in main** is purely for testing/awaiting sample program completion. You do not need to call `join` after every callback in a production pipeline.

**Do not generalize the thread name**: that name was configured by the example itself. With a different Executor, callbacks may run on different threads with different execution schedules.

## 16. When to Avoid the Common Pool and Blocking Work?

**ForkJoinPool.commonPool** is typically shared across many parts of a JVM. An Async callback without an explicit Executor may use the common pool; if the callback performs long blocking I/O or unbounded task counts, it risks causing resource contention with other work.

An unsafe pattern if overused:

~~~java
CompletableFuture<String> ready =
        CompletableFuture.completedFuture("id-42");

// Hypothetical blocking I/O, should not be pushed into common pool at high load:
// CompletableFuture<String> loaded =
//         ready.thenApplyAsync(id -> blockingNetworkCall(id));
~~~

**blockingNetworkCall** is a hypothetical method; the snippet is commented out so it cannot be mistaken for a runnable program.

Ways to improve:

1. If a library provides a **truly asynchronous** API, prefer using it and composing `CompletionStage`s.
2. If blocking I/O is unavoidable, consider a **separately managed Executor**, along with task limits, timeouts, and load policies.
3. For short CPU tasks, use a CPU-appropriate executor rather than mixing with unbounded blocking tasks.
4. Monitor metrics: queue length, concurrency, latency, failed stage counts, and wait times.
5. Never call `join/get` inside a task on a small pool to wait for another task that also needs that same pool, as this can cause lack of progress or deadlock.

**With Java 21+**, virtual threads are a current option for many blocking I/O tasks; however, they do not turn blocking I/O calls into asynchronous APIs, and do not solve backpressure on their own. The main focus here remains using `thenApply`/`thenAccept`/`thenRun` from Java 8.

## 17. CompletableFuture<Void> Is a Valid Workflow Endpoint

A service might define:

~~~java
CompletionStage<Void> notifyAndAudit(String message) {
    return CompletableFuture.completedFuture(message)
        .thenAccept(value -> sendNotification(value))
        .thenRun(() -> markNotificationStageDone());
}
~~~

This is **illustrative code**: `sendNotification` and `markNotificationStageDone` are methods to be implemented in the service.

Returning **CompletionStage<Void>** allows callers to:

- Keep registering callbacks when the sequence of operations finishes.
- Attach error handling for both the notification step and the mark-done step.
- Await/check status at the application boundary without needing a return value.
- Combine multiple workflows using `allOf` after converting to `CompletableFuture` when needed.

**Side-effect reality:** if `sendNotification` fails, the `thenAccept` stage completes exceptionally; `thenRun` does not run. Yet if an external system already executed partway before throwing, `CompletableFuture` cannot roll it back automatically. Business design must specify retries/idempotency separately.

## 18. thenApply vs. thenCompose: Avoid Accidentally Nesting Futures

Suppose the transformation function returns a **CompletableFuture<Integer>** instead of an integer directly.

~~~java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(7);

CompletableFuture<CompletableFuture<Integer>> nested =
        source.thenApply(n ->
                CompletableFuture.completedFuture(n * 3));

CompletableFuture<Integer> flat =
        source.thenCompose(n ->
                CompletableFuture.completedFuture(n * 3));
~~~

**thenApply** converts T to U, so U here is **CompletableFuture<Integer>**, resulting in a nested stage. To get 21 from `nested` in the example, you have to join twice.

**thenCompose** is designed for when a callback creates **a new CompletionStage**, automatically flattening it so you receive a single stage with the final result.

This distinction is valuable when real logic requires another async service call based on the previous result. Never write `thenApply` returning a Future and immediately call **`join()` inside the Function** just to peel off a `CompletableFuture` layer; use `thenCompose` to keep composition asynchronous.

## 19. What Can You thenApply After thenAccept?

**thenAccept** returns **CompletableFuture<Void>**, so the input type of the next step is `Void`:

~~~java
CompletableFuture<Void> afterAccept =
        CompletableFuture.completedFuture("hello")
            .thenAccept(System.out::println);

CompletableFuture<String> signal =
        afterAccept.thenApply(ignored -> "acknowledged");
~~~

Here the `thenApply` callback receives a **Void** parameter, which is `null` when the previous stage completes normally. It produces `"acknowledged"` **regardless of what the original String result was**; this creates a new signal upon completion, not a way to recover the original String.

When you only need to run a task without input, **afterAccept.thenRun(...)** is usually clearer. When you need the original result, keep a reference to `source` or the stage holding T.

### Avoiding type assignment mistakes

~~~java
CompletableFuture<Integer> f =
        CompletableFuture.completedFuture("abc")
            .thenApply(String::length); // Correct.

CompletableFuture<Void> consumed =
        f.thenAccept(System.out::println); // Correct.

CompletableFuture<Void> finished =
        consumed.thenRun(() -> System.out.println("finish")); // Correct.
~~~

Generic types are an important part of the API contract. The compiler prevents many errors like assigning `Void` to `Integer` or passing a parameterized lambda to `Runnable`.

## 20. Error Termination, Cancellation, and Throwing Errors from Callbacks

Consider an uncompleted `CompletableFuture`:

~~~java
CompletableFuture<Integer> broken = new CompletableFuture<>();

CompletableFuture<Integer> next =
        broken.thenApply(n -> n + 1);

broken.completeExceptionally(
        new IllegalStateException("failed"));
~~~

**thenApply** does not run because `broken` did not complete normally, and `next` completes exceptionally. With `thenAccept` and `thenRun` attached directly to `broken`, the behavior is the same.

**Cancellation** in `CompletableFuture` is treated as a form of exceptional completion. When the source is cancelled, normal dependents will not run their success callbacks. However, **cancelling a dependent is not a reverse-cancellation protocol for running upstream tasks**; explicit cancellation and resource release must be designed separately.

**If a callback throws an exception**, only the stage created by that callback and stages depending on it are affected in completion state. Independent branches already started are not automatically rolled back.

### join and get

- **join()** waits when needed, returning T or throwing an unchecked exception (typically `CompletionException`).
- **get()** waits when needed and follows checked exception contracts such as `InterruptedException`, `ExecutionException`.
- **get(timeout, unit)** sets a wait bound on the calling thread; a wait limit does not automatically implement timeouts for all upstream business operations.
- When a **CompletableFuture<Void>** completes normally, `join`/`get` returns `null`.

Never call `join`/`get` on UI/event-loop threads or inside executors prone to deadlock. In console test programs, calling it in `main` to await the final stage is reasonable.

## 21. Testing Continuations Accurately Without Relying on Timing

To test the three methods:

**Testing transformations (thenApply)**

- Use `completedFuture` with a predetermined value.
- Verify the returned stage has the right result and type.
- For lambdas throwing exceptions, verify the returned stage completes exceptionally.

**Testing consumption (thenAccept)**

- Use `AtomicReference`/`AtomicInteger` or a test double to record the received value.
- Join the stage returned by `thenAccept`, then assert the side effect.
- Do not rely on `System.out` if strong assertions are needed in unit tests.

**Testing signals (thenRun)**

- Use `AtomicBoolean`/`AtomicInteger` to confirm the Runnable ran after the parent stage succeeded.
- Test an exceptionally completed source and ensure the callback does not run.
- Do not assert order between two independent branches using millisecond sleeps.

**Testing Async**

- Use a test-controlled Executor, such as a named single-thread executor or manual executor.
- Synchronize via completed stages/latches rather than arbitrary `Thread.sleep`.
- Do not assert specific threads for non-async methods since the contract makes no such guarantee.

**Testing errors and cancellation**

- Create a source with **new CompletableFuture<>()**, then call `completeExceptionally`/`cancel`.
- Verify the callback is not called and dependent stages are marked failed.
- If there is a recovery stage, verify the fallback is returned and only affects the attached branch.

## 22. Pure Java 8: Short Compilable Example

The two main examples above use APIs present since Java 8. Here is an additional minimal example, compiled with **javac --release 8** to verify syntax and API compatibility.

Create the file **BasicContinuationsJava8.java**:

~~~java
import java.util.Locale;
import java.util.concurrent.*;

public class BasicContinuationsJava8 {
    public static void main(String[] args) {
        CompletableFuture<Integer> stage =
                CompletableFuture.completedFuture(" hello ")
                    .thenApply(String::trim)
                    .thenApply(String::length);
        CompletableFuture<Void> accepted =
                stage.thenAccept(x ->
                        System.out.println("length: " + x));
        CompletableFuture<Void> done =
                accepted.thenRun(() ->
                        System.out.println("done"));
        done.join();
        System.out.println("value: " + stage.join());
        System.out.println("void value: " + done.join());
    }
}
~~~

Commands with a JDK having javac:

~~~bash
javac BasicContinuationsJava8.java
java BasicContinuationsJava8
~~~

**Verified stdout:**

~~~text
length: 5
done
value: 5
void value: null
~~~

The program only uses `CompletableFuture`, lambdas, method references, and methods available since Java 8; no external libraries are needed.

**Semantic note:** this example's stdout is fixed by dependency relationships. Do not use a single execution result to claim that non-Async callbacks always use the main thread in every situation.

## 23. Choosing Methods in Real-World Scenarios

| Need | Usually appropriate approach | Note |
| --- | --- | --- |
| Normalize customer name | `thenApply(String::trim)` | Returns new String data |
| Sum total from loaded items | `thenApply(items -> calculate(items))` | Returns total type |
| Write a processed value to a sink | `thenAccept(value -> write(value))` | Returns Void stage; control side effects |
| Emit signal after sending data succeeds | `sentStage.thenRun(() -> signal())` | Receives no payload; success path only |
| Call a second async API source | `thenCompose(value -> fetchAsync(value))` | Avoids nested CompletableFuture |
| Turn error into fallback value | `exceptionally(error -> fallback)` | Converts error branch to result of same type |
| Inspect both result and error | `whenComplete((v,e) -> audit(v,e))` | Do not use thenRun in place of finally |
| Control callback execution thread | `thenApplyAsync(fn, executor)`, ... | Manage Executor and load |
| Two independent branches must both finish | `allOf(first, second)` | Does not enforce order between the two branches |

**Project reality:** use `CompletableFuture` to describe **chains of dependent tasks**, not to replace every synchronous operation. A tiny operation on an existing value can use non-Async `thenApply`; a blocking I/O task needs an appropriate execution environment; a workflow with critical side effects needs completion/error monitoring.

## 24. Mistakes to Avoid

1. **Using `thenAccept` when result T is still needed:** it returns `CompletableFuture<Void>` and does not retain T as output.
2. **Using `thenRun` and trying to read T:** Runnable takes no parameters.
3. **Using `thenApply` just to println without returning a value:** Function's lambda must return U; use `thenAccept` for side effects.
4. **Treating `thenRun` as `finally`:** it only runs after normal completion of the parent stage.
5. **Assuming non-async always runs on the main thread:** there is no such guarantee.
6. **Assuming Async always creates a new thread:** it usually runs via a pool or supplied Executor.
7. **Relying on callback registration order on the same source:** independent branches have no order guarantee.
8. **Blocking with `join` after every step:** turns what should be an async flow into a synchronous waiting chain.
9. **Using `thenApply` with a Function returning `CompletionStage` and calling `join` inside the Function:** creates nested or blocking designs; consider `thenCompose`.
10. **Swallowing exceptions:** stages can fail; handle or propagate them appropriately.
11. **Not joining/observing a side-effect stage at boundaries requiring reliability:** errors can be missed.
12. **Using the common pool for heavy, uncontrolled blocking I/O:** causes resource contention and latency.
13. **Forgetting to shut down a dedicated `ExecutorService`:** leaks resources / prevents JVM exit.
14. **Treating a callback receiving null as a completion error:** `CompletableFuture` can complete normally with null; lambdas need a null policy.
15. **Assuming cancelling one stage guarantees cancelling the root task:** cancellation and progress need explicit coordination policies.
16. **Putting non-idempotent side effects in branches retried arbitrarily:** may execute multiple times under application orchestration.

## 25. Exercises and Answers

### Exercise 1 — Choosing a method

**Prompt:** From `CompletableFuture<String>`, convert the name to uppercase and continue using the result.

**Answer:** **`thenApply(String::toUpperCase)`**; the result is `CompletableFuture<String>`.

### Exercise 2 — Printing data

**Prompt:** From `CompletableFuture<Integer>`, print the value to the console without returning new data.

**Answer:** **`thenAccept(System.out::println)`**; the result is `CompletableFuture<Void>`.

### Exercise 3 — Completion signal

**Prompt:** After a stage succeeds, print `"Done"`, without needing the previous stage's value.

**Answer:** **`thenRun(() -> System.out.println("Done"))`**.

### Exercise 4 — Does it run when source fails?

**Prompt:** The `source` stage fails, then `source.thenRun(() -> sendSignal())`.

**Answer:** **The Runnable does not run**; the `thenRun` stage completes exceptionally. To observe both success and failure, use `whenComplete`/`handle`.

### Exercise 5 — `thenRun` after `thenAccept` or on the same `source`?

**Prompt:** Require that updating a metric runs only after sending a notification.

**Answer:** **`source.thenAccept(send).thenRun(updateMetric)`**; do not attach two independent branches to `source` and rely on line order.

### Exercise 6 — Return types

**Prompt:** `CompletableFuture<String>` calls `thenApply(String::length)`, then `thenAccept(n -> ...)`, then `thenRun(...)`. What are the stage types in order?

**Answer:** `CompletableFuture<Integer>`, `CompletableFuture<Void>`, `CompletableFuture<Void>`.

### Exercise 7 — Nested future

**Prompt:** Callback returns `CompletableFuture<User>` from an async service.

**Answer:** Consider **`thenCompose`** instead of `thenApply` to avoid `CompletableFuture<CompletableFuture<User>>`.

### Exercise 8 — Need callback to run on a dedicated Executor?

**Answer:** Use an overload like **`thenAcceptAsync(action, executor)`**; the executor's lifecycle and resources must be managed by the application.

### Exercise 9 — Does `thenAccept` returning null mean it hasn't run?

**Answer:** No. A `Void` stage completing normally carries no result, so `join` returns null; check completion/exceptions separately.

### Exercise 10 — Do three branches from the same future have an order?

**Answer:** No ordering guarantee exists among independent callbacks. For ordering, chain stages; to wait for all to complete, use `allOf`.

### Exercise 11 — What if a `thenApply` callback throws an exception?

**Answer:** The dependent stage completes exceptionally; subsequent success-only `then...` stages attached to it will not run. `exceptionally`/`handle` can be used per policy.

### Exercise 12 — Should `thenApplyAsync` be used for long blocking I/O without passing an Executor?

**Answer:** Not by default; it typically uses `CompletableFuture`'s common pool. For blocking I/O, consider an async API or a dedicated Executor with load limits, timeouts, and metrics.

## 26. Summary and Official References

**10 points to remember:**

1. **thenApply** receives T, returns U, producing `CompletableFuture<U>`.
2. **thenAccept** receives T to perform an action, producing `CompletableFuture<Void>`.
3. **thenRun** does not receive T, producing `CompletableFuture<Void>`.
4. All three **run on the normal completion path** of the parent stage, not as handlers running regardless of error.
5. `thenAccept`/`thenRun` **have no business result**; `join` on a normally completed `Void` stage returns null.
6. **Chaining** creates clear dependencies; **branching** carries no ordering guarantee between independent callbacks.
7. Non-async **guarantees no specific thread**; Async uses the asynchronous execution mechanism and has an overload taking an Executor.
8. Use **thenCompose** when the callback creates a new `CompletionStage`; `thenApply` when the callback returns a direct value.
9. **exceptionally, handle, whenComplete** each have distinct roles in handling and observing errors.
10. Choose appropriate Executors and side effects, avoiding blocking and forgotten failed stages.

**Oracle Java SE 25 Official Documentation (Current APIs):**

- CompletableFuture: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- CompletionStage: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html
- Function: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html
- Consumer: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Consumer.html
- Runnable: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runnable.html
- Executor and ExecutorService: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html and https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html
- ForkJoinPool: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html

**Version scope:** `thenApply`, `thenAccept`, `thenRun`, and their `Async` overloads exist since Java 8 and remain supported. The main programs ran on JDK 17+; the short example was compiled targeting Java 8. This article does not use legacy APIs as primary solutions.
