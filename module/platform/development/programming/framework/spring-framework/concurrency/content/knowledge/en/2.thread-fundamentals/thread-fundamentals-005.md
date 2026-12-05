# happens-before Guarantees on Task Submission and Result Retrieval

In Spring, offloading processing to a `TaskExecutor`, `@Async`, or a `CompletableFuture` chain does more than switch execution threads. It also creates data handoff points between threads that may be running on different CPU cores.

A critical question is: **is the background task guaranteed to see the data the calling thread just prepared, and is the calling thread guaranteed to see the data the task just produced?** The *happens-before* relationship in the Java Memory Model answers this question. Understanding it properly helps avoid two extremes: adding locks everywhere, or assuming that using an executor automatically makes any shared object thread-safe.

This lesson belongs to the thread-foundations section of Spring Concurrency. Its goal is to design proper input handoff, result retrieval, and state management in applications using thread pools, async tasks, and concurrent processing.

## 1. What Does happens-before Guarantee?

Suppose thread A writes to a field, and then thread B reads that field. The fact that the write occurred earlier on a wall clock is not enough to prove B will observe the latest value.

The Java Memory Model defines rules specifying when the memory effects of one action must be visible to another action. If action A *happens-before* action B, the memory effects of A are guaranteed to be visible to B according to the memory model. This covers the visibility and ordering constraints required for multithreaded programs.

Two foundational rules are needed in this lesson:

- **Program order within a single thread:** each action happens-before every subsequent action in that thread's program order.
- **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

The notation `A →HB B` below means A happens-before B. This is a program-level guarantee; do not read this notation as a wall-clock timing measurement.

Happens-before also does not mean every operation executes atomically. For example, having a valid data-handoff path does not make `counter++` thread-safe when multiple tasks update `counter` concurrently.

## 2. Two Handoff Points of Executor and Future

Java concurrency APIs provide essential memory consistency guarantees:

1. Actions in a thread prior to submitting a task to an `Executor` happen-before the execution of that task begins.
2. With `ExecutorService`, actions prior to submitting a task happen-before the task's actions; the task's actions in turn happen-before retrieving the result via the corresponding `Future.get()`.

To apply the second rule clearly, the examples in this lesson consider cases where `get()` returns normally with a result. Timeouts, interrupts while waiting, and task cancellation must be evaluated separately.

```text
Calling thread                    Task-executing thread

Prepare input
       |
       | program order
       v
Submit task ---------------------> Task starts
               happens-before           |
                                        v
                                  Read input
                                        |
                                        v
                                  Compute, write result
                                        |
Receive result via get() <--------------+
               happens-before
       |
       v
Use result
```

This can be summarized as a chain:

```text
write input
    →HB execute task
    →HB retrieve result via Future.get()
    →HB use result in receiving thread
```

Inputs must be prepared **before the submission point**, and outputs must be read **after a valid result-retrieval point**. Both sides matter.

## 3. Example: One Task Owns Input, One Thread Receives Output

The example below uses core Java APIs to clarify the executor contract. The `record` syntax requires Java 17 or higher in a modern Spring Boot application context.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SubmissionExample {
    static final class Draft {
        String customerId;
        final List<String> lines = new ArrayList<>();
    }

    record Report(String customerId, int lineCount) {}

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Draft draft = new Draft();
            draft.customerId = "customer-42";
            draft.lines.add("item-A");
            draft.lines.add("item-B");

            Future<Report> future = executor.submit(() ->
                new Report(draft.customerId, draft.lines.size())
            );

            // Do not mutate draft or draft.lines after submitting the task.
            Report report = future.get();
            System.out.println(report.customerId());
            System.out.println(report.lineCount()); // 2
        } finally {
            executor.shutdown();
        }
    }
}
```

The fields of `Draft` are not `volatile`, and `ArrayList` is not a concurrent collection. Nevertheless, the example is used safely because:

1. The calling thread fully prepares `draft` before `submit()`.
2. The submission point establishes a happens-before relationship from those preparation writes to the task.
3. The calling thread stops mutating `draft` after submission; the task only reads it.
4. The task creates `Report` and returns it.
5. The calling thread retrieves the result via `get()` before using it.

Safety here comes from **proper handoff combined with data ownership**, not from the `Draft` class itself. If another thread mutated the list concurrently, that reasoning would no longer hold.

In business code, prefer immutable inputs so this ownership rule is much easier to uphold. Using a mutable object here only illustrates that the handoff point already provides a specific memory guarantee.

## 4. Submitting a Task Does Not Copy Data

An executor receives a task holding references to input objects. It does not automatically deep-copy the entire object graph reachable by the task.

The following snippet has a data race:

```java
Draft draft = new Draft();
draft.customerId = "customer-42";
draft.lines.add("item-A");

Future<Report> future = executor.submit(() ->
    new Report(draft.customerId, draft.lines.size())
);

draft.lines.add("item-B"); // May overlap with the task reading lines.
```

Adding `item-B` happens after task submission. Therefore, the handoff rule at `submit()` does not guarantee that the task sees this mutation in any controlled order. Two threads access the same `ArrayList`, with at least one writer and no proper synchronization.

Do not fix this by adding `Thread.sleep()` to "let the other thread finish." Sleeping does not establish the required happens-before edge, and scheduling varies with system load.

A cleaner design is to take a snapshot:

```java
record ReportRequest(String customerId, List<String> lines) {
    ReportRequest {
        lines = List.copyOf(lines);
    }
}

ReportRequest request = new ReportRequest(
    draft.customerId,
    draft.lines
);

Future<Report> future = executor.submit(() ->
    new Report(request.customerId(), request.lines().size())
);
```

This example uses `String` elements, which are immutable. `List.copyOf()` only copies the list structure; if elements themselves are mutable objects, those objects could still be shared. Moreover, creating the snapshot must happen while the source is exclusively owned or properly synchronized. Copying a collection while another thread mutates it does not make the copy safe.

## 5. Applying This in Spring with ThreadPoolTaskExecutor

A Spring-managed executor can be used to submit tasks and retain a `Future`. The configuration below bounds thread counts and queued tasks to highlight both handoff points and resource limits.

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ReportExecutorConfig {
    @Bean("reportExecutor")
    public ThreadPoolTaskExecutor reportExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("report-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }
}
```

Spring manages initialization and lifecycle for this bean. These numbers are purely illustrative; production settings must reflect load, I/O wait times, and database or downstream service limits.

```java
import java.util.List;
import java.util.concurrent.Future;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.stereotype.Service;

@Service
public class ReportService {
    private final AsyncTaskExecutor executor;

    public ReportService(
            @Qualifier("reportExecutor") AsyncTaskExecutor executor) {
        this.executor = executor;
    }

    public Future<Report> createReport(ReportRequest request) {
        return executor.submit(() ->
            new Report(request.customerId(), request.lines().size())
        );
    }

    public record ReportRequest(String customerId, List<String> lines) {
        public ReportRequest {
            lines = List.copyOf(lines);
        }
    }

    public record Report(String customerId, int lineCount) {}
}
```

In this usage, `ThreadPoolTaskExecutor` hands off work through Java's executor mechanism. Inputs prepared prior to submission are visible to the task per the handoff rule. Callers retrieve results through `Future.get()`.

If both pool and queue reach capacity, submission may be rejected. With Spring executors, handle `TaskRejectedException` at an appropriate application boundary. Memory-visibility guarantees do not guarantee that every request will be accepted or finish executing.

## 6. Retrieving Results: Successful Wait, Timeout, and Interrupts

A thread retrieving results typically needs to bound its wait time rather than calling `get()` indefinitely:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public ReportService.Report awaitReport(
        Future<ReportService.Report> future) {
    try {
        return future.get(500, TimeUnit.MILLISECONDS);
    } catch (TimeoutException ex) {
        future.cancel(true);
        throw new IllegalStateException("Timed out generating report", ex);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Waiting thread was interrupted", ex);
    } catch (ExecutionException ex) {
        throw new IllegalStateException(
            "Report generation task failed", ex.getCause()
        );
    }
}
```

This method illustrates a simple error policy. Real APIs can translate those outcomes into appropriate domain errors or HTTP statuses.

Three cases must be kept separate:

- `get()` with timeout returns normally: the task result has been received and can be used under the handoff contract.
- `get()` throws `TimeoutException`: you only know the wait deadline elapsed. You cannot conclude the task has finished or that side effects have stopped.
- `cancel(true)`: requests cancellation and may send an interrupt to the executing thread; it is not a forcible kill switch for arbitrary code.

After a timeout or cancellation, do not read a mutable output object that the task might still be mutating. If you need to know whether a task with side effects has truly stopped, design a completion-confirmation protocol, idempotency, or explicit business state.

`Future.get()` can also throw `CancellationException` if the future was already cancelled. This example lets that runtime exception propagate; a complete API should decide how cancellation is represented to callers.

## 7. Observation Points Easily Confused with Result Retrieval

| Observation | What Can Be Concluded? | Proper Usage |
|---|---|---|
| `future.get()` returns normally | A result exists along with the memory guarantee of result retrieval | Read the returned result |
| `future.get(timeout, unit)` times out | Waiting expired | Apply timeout policy; do not read intermediate state |
| `future.isDone()` returns `true` | The future completed, possibly via success, error, or cancellation | Check status; still use result-retrieval API to distinguish outcomes |
| `Thread.sleep(...)` finished | The current thread waited for a duration | Never use to prove another task completed |
| Log shows "done" | A log statement was written | Operational diagnostics; does not replace result-handoff protocols |

In particular, do not rely on `isDone()` alone to infer the full memory-consistency contract stated for `Future.get()`. When a result is needed, retrieve it through the proper API rather than polling a flag and reading an external shared field.

## 8. @Async Preserves Input and Output Requirements

When an `@Async` call passes through Spring's proxy and is submitted to an executor, the task-submission boundary still matters. The call does not copy method arguments.

For example, if `@Async` receives a `ReportRequest` holding a mutable list and the HTTP thread keeps mutating that list after the method returns a future, both threads can still race. Prepare independent or immutable inputs before invoking the proxied method.

Points to remember:

- Async support must be enabled and calls must go through the bean proxy for `@Async` to take effect under Spring's common proxy model.
- Internal calls from one method to another on the same object normally bypass the proxy. Never assume they create a thread handoff.
- `@Async` returning `Future` or `CompletableFuture` allows callers to track and retrieve results. Simply declaring that return type does not mean the caller waited for completion.
- `@Async void` provides no result for the caller to `get()`. Handling errors via an async-void handler does not create an output-retrieval protocol.

Distinguish "the method returned" from "the work completed." With async calls, the caller may already hold a future while the task is still sitting in the queue.

## 9. CompletableFuture: Expressing Dependencies via Stages

`CompletableFuture` expresses that a step runs only after a prior step completes. Instead of having multiple tasks read and write a shared variable, pass values along the stage chain:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<ReportService.Report> buildReport(
        ReportService.ReportRequest request,
        Executor reportExecutor) {
    return CompletableFuture
        .supplyAsync(
            () -> new ReportService.Report(
                request.customerId(), request.lines().size()
            ),
            reportExecutor
        )
        .thenApply(report -> {
            if (report.lineCount() == 0) {
                throw new IllegalArgumentException("Empty report");
            }
            return report;
        });
}
```

Here, the validation stage receives the exact result produced by the preceding stage. `thenApply()` is not forced to run on a new thread; it may run on the thread completing the previous stage or a thread participating in completion processing. Never guess the executing thread from the method name.

When execution must continue on a chosen executor, use `thenApplyAsync(function, executor)`. Switching threads does not create another copy of `report` and does not permit another branch to mutate that same object freely.

When calling `get()` to retrieve the final outcome, `CompletableFuture` also implements `Future`. `join()` is another common retrieval method with different exception wrapping; do not extrapolate from these two retrieval methods that status checks or reading external fields offer equivalent handoff guarantees.

An unrelated `CompletableFuture` does not create a dependency with another future. Use `thenCompose()`, `thenCombine()`, or an appropriate combinator when a subsequent step genuinely depends on a prior result.

## 10. Two Consecutive Submissions Do Not Make Tasks Dependent

A common misconception is: the caller submits A then submits B, so B must see all writes made by A.

```java
final class SharedState {
    int value;
}

SharedState state = new SharedState();

Future<?> first = executor.submit(() -> state.value = 42);
Future<Integer> second = executor.submit(() -> state.value);
```

With a multi-threaded pool, both tasks may run concurrently. Submitting B after submitting A creates no happens-before edge from A's write to B's read. You cannot expect `second.get()` to always return `42`.

The simplest conceptual fix is to retrieve A's result before submitting B:

```java
Future<?> first = executor.submit(() -> state.value = 42);
first.get();

Future<Integer> second = executor.submit(() -> state.value);
int value = second.get(); // 42, assuming no other thread modifies state.
```

Now there is a transitive chain:

```text
A writes state.value
    →HB first.get() retrieves result
    →HB submit B
    →HB B reads state.value
```

However, blocking a thread to chain each step is rarely good design for long asynchronous pipelines. Passing `42` as a return value and chaining stages is usually easier to read, easier to test, and avoids shared mutable state.

Do not place a "submit child task and wait for it" pattern inside a bounded pool without resource analysis. If all workers block waiting for child tasks that also need the same pool, progress can stall. Correct memory visibility alone is not enough to guarantee execution progress.

## 11. Singleton Beans Can Still Contend

Most Spring services are singletons. Multiple requests or tasks can call the same instance concurrently.

```java
@Service
public class UnsafeCounterService {
    private int completed;

    public void markCompleted() {
        completed++;
    }
}
```

Even when every task is submitted and retrieved properly, multiple tasks can still execute `completed++` concurrently. This is a read-modify-write sequence; two updates can overwrite each other.

Depending on business semantics, use `AtomicInteger`, a lock protecting a multi-field invariant, or move data to an appropriate state store. Simply changing `completed` to `volatile` does not make the increment atomic.

A much easier-to-control design keeps immutable dependencies and per-task local variables inside services, returning independent results. Whenever shared state is unavoidable, define an explicit synchronization mechanism for it.

## 12. Data Visibility Is Not Context Propagation

Memory guarantees at submission time do not mean the worker shares the caller's `ThreadLocal` values. In Spring applications, this affects MDC, security context, request metadata, and thread-bound transactions.

For example, an HTTP thread puts a correlation ID into MDC and submits a task. The worker may properly see the handed-off `request` object yet still lack the correlation ID in its own MDC.

Solve these with dedicated context-propagation mechanisms, such as a `TaskDecorator` for logging context or the appropriate integration for security context. Whenever setting context on a worker, clear or restore it in a `finally` block so context does not leak into the next task.

Similarly, a transaction bound to the calling thread does not automatically follow an async task. Never pass mutable entities or resources bound to a persistence context to a worker and rely on happens-before to claim they are safe. Pass required data values and design transaction boundaries for the background work itself.

Virtual threads do not change any of the core reasoning in this lesson: data must still be handed off safely, shared state managed, and result retrieval placed properly. Increasing thread counts solves neither data races nor database connection limits.

## 13. How to Audit a Real Processing Flow

For a background report-generation workflow, trace the data path as follows:

1. **Where are inputs created?** Identify every object the worker will read, including elements nested inside collections.
2. **What is the exact submission point?** This may be `submit()`, `execute()`, or an `@Async` call that truly passes through the proxy.
3. **After submission, who still writes to the inputs?** If multiple parties write or read/write concurrently, isolate data or add synchronization.
4. **How is output retrieved?** Prefer returning results through a future or stage chain. With `execute(Runnable)`, design an explicit completion mechanism if the caller needs to wait.
5. **What happens when waiting fails?** Timeouts, interrupts, and cancellation must not grant permission to read partially written data.
6. **Is there shared state or thread-bound context?** Handle both separately from input/output handoff points.
7. **Do tasks depend on or wait for each other?** Verify both data order and that the pool still has workers available to execute awaited subtasks.

Prove a concrete happens-before path for every data handoff. If the explanation relies on "the task probably ran already," "we waited long enough," or "Spring makes it safe," the design is still missing an essential link.
