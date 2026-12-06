# Impact of Discard Policies on Futures and Waiting Callers

## 1. Removing a task from the queue is not synonymous with cancelling its Future

A service using ThreadPoolExecutor usually holds unstarted tasks in a queue. When the system is overloaded, the application may want to remove a task from the queue to free space for new work. However, if the task was submitted via submit(), the caller has usually received a Future object and may be waiting on get().

This is an easy source of bugs: **removing a task from the queue does not automatically transition that task's Future to a completed or cancelled state**. If a task is taken out of the queue before a worker runs it while the Future remains incomplete, a get() call has no result to receive and may wait indefinitely.

Three actions must be separated:

1. **Remove:** removes a specific Runnable object from the work queue if it is still there.
2. **Cancel:** requests the Future to transition to the cancelled state, wakes waiting threads, and can send an interrupt to a running worker.
3. **Purge:** cleans cancelled Future tasks out of the queue to release references and queue capacity.

This lesson belongs to the ThreadPoolExecutor chapter of module JAVA_VERSION_JAVA5. APIs such as Future, FutureTask, ThreadPoolExecutor.remove(), purge(), and rejection handlers are still used in modern Java. The content focuses on the state contract and how to prevent callers waiting on results from hanging when tasks are discarded.

After this lesson, you can:

- Explain why removing from the queue does not automatically complete a Future.
- Distinguish queue removal, cancellation, purge, and shutdown.
- Identify Futures forgotten by rejection policies.
- Understand the impact of DiscardPolicy, DiscardOldestPolicy, and CallerRunsPolicy.
- Cancel Futures properly to release waiters and handle interrupts.
- Coordinate FutureTask with ThreadPoolExecutor.remove() when removing a specific task is needed.
- Handle waiting tasks when calling shutdownNow().
- Design rejection handlers, timeouts, and shutdown procedures that do not leave Futures pending indefinitely.

## 2. A Future has its own state, independent of queue position

Future<V> represents the state and result of a computation. A Future can be unstarted, running, normally completed, exceptionally completed, or cancelled. The Runnable's position in the queue is a separate concern.

With FutureTask<V>, the lifecycle at the API level can be pictured as:

~~~text
                 NEW
                  |
          +-------+--------+
          |                |
        run()            cancel()
          |                |
          v                v
     RUNNING*          CANCELLED
       |   |
       |   +---- exception ----> COMPLETED (exceptional)
       |
       +-------- result -------> COMPLETED (normal)

* RUNNING là trạng thái diễn giải; các trạng thái nội bộ chi tiết
  không phải API công khai để ứng dụng tự điều khiển.
~~~

Future.isDone() returns true when the task completes in any manner, including normal completion, failure, or cancellation. isCancelled() returns true only when the Future has been cancelled.

A task sitting in the queue may have its Future in the NEW state. If the task is removed without anyone calling cancel(), the Future remains incomplete. The queue is not where Future state lives; it only determines whether a task has the chance to be picked up by a worker to run.

| Situation | Task location | Future state |
| --- | --- | --- |
| Submitted and waiting for worker | In queue | Usually NEW |
| Worker picked up task, running | No longer in queue | Executing, Future not yet completed |
| Task returned result | No longer in queue | Done, not cancelled |
| Task threw exception | No longer in queue | Done, not cancelled; get throws ExecutionException |
| Future cancelled while waiting | May remain in queue until cleaned | Done and cancelled |
| Runnable removed without cancelling | No longer in queue | May remain NEW and wait forever |

Point to remember: **a Future only finishes when the computation completes or a state-transition operation such as cancellation occurs; deleting a reference from the queue does not change that state by itself.**

## 3. What does ThreadPoolExecutor.remove(task) actually do?

ThreadPoolExecutor.remove(Runnable task) attempts to remove the exact Runnable object passed in from the internal work queue. The method returns true if the task was removed, false if the task was not in the queue or could not be removed at that moment.

~~~java
boolean removed = executor.remove(task);
~~~

remove() does NOT mean:

- Does not call Future.cancel() for the task.
- Does not interrupt a worker executing the task.
- Does not change the result or state of the Future attached to the task.
- Does not guarantee the task was not taken by a worker right before remove checked the queue.

If the task has already been taken from the queue by a worker, remove() usually returns false. The task may be running or already finished. In that case, requesting cancellation of the computation requires acting on the appropriate Future handle.

### Queue removal and Future state are two different axes

~~~text
                 Task trong queue?
                 /             \
               Có               Không
               |                 |
          remove(task)       Worker có thể
               |             đã lấy task
          +----+----+             |
          |         |             v
       removed    not found    cancel(Future)
          |
          v
   Future vẫn có thể NEW
          |
          +---- cancel() ----> CANCELLED
          |
          +---- không cancel -> get() có thể chờ vô hạn
~~~

remove() is useful when the application wants to free queue space, but if the task has a Future handle, you must explicitly decide what state callers will observe after dropping the task.

## 4. Example: remove succeeds yet get still waits

The standalone example below creates a busy worker, then puts another FutureTask into the queue. We remove the FutureTask from the queue without cancelling it yet.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class RemoveWithoutCancelDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(2));

        CountDownLatch workerStarted = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                workerStarted.countDown();
                try {
                    releaseWorker.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            workerStarted.await();

            FutureTask<String> queued =
                    new FutureTask<>(() -> "completed");

            executor.execute(queued);

            boolean removed = executor.remove(queued);
            System.out.println("removed = " + removed); // true
            System.out.println("done = " + queued.isDone()); // false

            // Không gọi queued.get() ở đây:
            // Future chưa hoàn tất và task đã bị lấy khỏi queue.
            queued.cancel(false);
            System.out.println("cancelled = " + queued.isCancelled()); // true
        } finally {
            releaseWorker.countDown();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

After remove(queued) returns true, the task will no longer be taken from the queue by a worker. However, queued.isDone() is still false because the remove operation did not touch FutureTask state. Calling queued.get() at that point would wait until the task runs or is cancelled.

The example proactively calls cancel(false) after remove to transition the Future to a terminal state. Because the task had not run yet, cancellation succeeds and waiters will receive CancellationException if they call get().

## 5. Why does submit() make remove more complicated?

When calling:

~~~java
Future<String> future = executor.submit(() -> calculate());
~~~

AbstractExecutorService usually wraps the Callable or Runnable in a RunnableFuture object, typically a FutureTask, and then passes that wrapper to execute(). The queue stores **the wrapper**, not necessarily the original Callable or Runnable object passed by the caller.

Therefore, the following snippet does not necessarily remove the submitted task:

~~~java
Runnable original = () -> calculate();
Future<?> future = executor.submit(original);

executor.remove(original); // Có thể false: queue giữ wrapper FutureTask.
~~~

remove() requires the exact Runnable object residing in the queue. Future<?> is the return API type; not every implementation guarantees it can be cast to Runnable. Some JDK implementations use FutureTask as the wrapper, but applications should not rely on that detail when holding only the Future contract.

If you need to explicitly remove a specific task, you can create a FutureTask yourself, keep the same object in both roles, and submit it with execute():

~~~java
FutureTask<String> task = new FutureTask<>(() -> calculate());

executor.execute(task);

// Khi cần hủy task:
task.cancel(false);
executor.remove(task);
~~~

Here task itself is both the Runnable placed into the queue and the Future handle. This pattern clarifies the link between task and Future, yet still requires handling races with workers: if a worker already took the task, remove can return false; cancellation remains necessary to update the Future.

For tasks submitted via submit(), keeping the Future to call cancel() is usually enough. If cancelled wrappers need to be cleaned from the queue, purge() is a more suitable API than trying to cast Future to Runnable.

## 6. Cancel first, then clean the queue

A generally safe and clear procedure is:

1. Call future.cancel(mayInterruptIfRunning) so the Future transitions to cancelled if possible.
2. If using ThreadPoolExecutor and needing to free queue space immediately, call remove(task) with the exact Runnable handle or call purge() to clear cancelled Futures.
3. Do not keep waiting for a normal result; the caller must handle CancellationException.
4. If the task is already running, the task must cooperate with interrupts and release resources.

~~~java
FutureTask<String> task = new FutureTask<>(() -> performWork());
executor.execute(task);

// Khi yêu cầu nghiệp vụ hủy công việc:
boolean cancelled = task.cancel(true);
boolean removed = executor.remove(task);

System.out.println("cancelled = " + cancelled);
System.out.println("removed from queue = " + removed);
~~~

Calling cancel first wakes waiters and gives the Future a terminal state. If the task is still in the queue, remove can free the slot immediately. If a worker has already picked up the task, remove usually fails, yet cancel(true) can send an interrupt to the running thread.

Another approach when many FutureTasks have been cancelled is:

~~~java
task.cancel(false);
executor.purge();
~~~

purge() traverses the queue and attempts to remove Futures that have already been cancelled. It does not replace cancel(): purge only clears tasks that already carry the cancelled state.

## 7. How does purge() differ from remove()?

| API | Target operated on | Effect on Future | Purpose |
| --- | --- | --- | --- |
| remove(task) | One specific Runnable | Does not auto-cancel | Deletes a specific task from the queue |
| purge() | Runnables in queue that are cancelled Futures | Does not trigger cancellation; Future must be cancelled beforehand | Cleans cancelled tasks from the queue |
| Future.cancel(...) | Future state | Transitions Future to cancelled if successful, can interrupt worker | Terminates handle and releases waiters |
| shutdownNow() | Running workers and waiting tasks | Does not automatically complete all waiting Futures | Stops accepting/running tasks and returns unstarted tasks |

Example:

~~~java
FutureTask<Void> first = new FutureTask<>(() -> doWork());
FutureTask<Void> second = new FutureTask<>(() -> doMoreWork());

executor.execute(first);
executor.execute(second);

first.cancel(false);
second.cancel(false);

// Các Future đã cancelled; purge dọn wrapper khỏi work queue.
executor.purge();
~~~

After cancelling, get() on each Future throws CancellationException. Calling purge only prevents the queue from continuing to hold references to cancelled tasks, which is especially helpful when the queue has a large backlog.

There is no need to call purge after every cancellation in every system. Weigh cancellation frequency, queue capacity, and the need to release references. purge() incurs queue traversal cost; if the queue is small or tasks are drained quickly, calling it too often may not yield commensurate benefit.

## 8. Rejection policies can cause Futures to never complete

Another serious issue arises when the queue is full or the executor has shut down. ThreadPoolExecutor invokes RejectedExecutionHandler. Some policies drop tasks without throwing an error.

When using submit(), the executor creates a Future wrapper first and then calls execute(wrapper). If the rejection handler **silently drops the wrapper**, submit() can return a Future to the caller even though the task will never run. The Future remains incomplete, so get() can wait indefinitely.

| Rejection policy | When queue is full and executor is active | When executor has shut down | Risk to Future |
| --- | --- | --- | --- |
| AbortPolicy | Throws RejectedExecutionException | Throws RejectedExecutionException | Caller knows immediately the task was rejected |
| CallerRunsPolicy | Runs task on thread calling submit | Drops task | Shutdown case can leave Future pending |
| DiscardPolicy | Drops new task, no error | Drops task | Dropped task's Future can stay pending forever |
| DiscardOldestPolicy | Drops task at head of queue then retries submitting new task | Does not rerun task | Old dropped task's Future can hang; new task on shutdown can also stay pending |

### 8.1. DiscardPolicy

DiscardPolicy does not throw an exception and does not automatically cancel the dropped task's Future. Therefore, the caller can receive a Future as though the task were accepted, and then wait on get() forever.

### 8.2. DiscardOldestPolicy

This policy removes the task at the head of the queue to make room for the new task and retries submitting the new task. The old task removed from the queue is not automatically cancelled. If the old task is a FutureTask, its handle may remain in the NEW state.

Additionally, if the executor has shut down, the policy does not re-execute the new task. The new task's Future can also remain incomplete if the handler does not report an error or cancel it.

### 8.3. CallerRunsPolicy

When the queue is full while the executor is still active, the task runs directly on the thread calling submit. In that case, the Future can complete normally before submit returns. However, if the executor has shut down, the policy does not run the task and drops it; the Future created by submit can remain pending.

**For tasks with a Future handle, do not choose a rejection policy that silently drops tasks unless there is a corresponding rule to terminate the Future.**

## 9. Example: submit with DiscardPolicy creates a pending Future

The following example intentionally uses a one-worker pool and a one-element queue. The first task occupies the worker, the second fills the queue, and the third is dropped by DiscardPolicy.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class DiscardFutureDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.DiscardPolicy());

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.submit(() -> {
                started.countDown();
                release.await();
                return "worker released";
            });

            started.await();

            Future<String> queued = executor.submit(() -> "queued");
            Future<String> discarded = executor.submit(() -> "discarded");

            System.out.println("queued done = " + queued.isDone()); // false
            System.out.println("discarded done = " + discarded.isDone()); // false

            try {
                discarded.get(100, TimeUnit.MILLISECONDS);
            } catch (TimeoutException expected) {
                System.out.println("discarded Future is still pending");
            }

            // Phải kết thúc Future đã bị bỏ để caller không chờ mãi.
            discarded.cancel(false);
            queued.cancel(false);
        } finally {
            release.countDown();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

The important outcome is that the dropped task's Future can still have isDone() == false. The timeout in the example only ends the timed wait; it does not fix the Future's state itself. cancel(false) is what transitions the handle to cancelled and wakes waiters.

In applications, there must be a way to identify which task was dropped so the right handle can be cancelled. If the handler drops tasks without returning information to the caller, tracking Futures can be very difficult; therefore AbortPolicy is usually easier to handle when tasks cannot be lost silently.

## 10. Writing a Future-aware rejection handler

One option is rejecting tasks with an exception so the caller clearly knows submission failed. This is the default behavior of AbortPolicy:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 4, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());
~~~

If business logic prefers rejected Futures to transition to cancelled instead of throwing an exception, you can use a handler that explicitly cancels tasks of type Future:

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;

public final class CancelRejectedFuturePolicy
        implements RejectedExecutionHandler {

    @Override
    public void rejectedExecution(
            Runnable task, ThreadPoolExecutor executor) {
        if (task instanceof Future<?>) {
            ((Future<?>) task).cancel(false);
            return;
        }

        throw new RejectedExecutionException(
                "Task rejected by executor");
    }
}
~~~

This handler ensures rejected Future tasks transition to cancelled, so callers do not wait indefinitely. For non-Future tasks, the handler throws an exception so work is not dropped silently.

The policy must be chosen according to the system contract. Some systems need to report overload errors to API callers; some want to return a cancelled Future; some must record tasks into a durable queue for retry. No rejection handler automatically solves business requirements unless it is decided whether rejected tasks are allowed to be lost.

If using DiscardOldestPolicy or writing a custom policy that drops old tasks, the handler must handle both **the Future of the old task taken from the queue** and the newly rejected task. Cancelling only the new task's Future is not enough. Manipulating the queue directly inside a rejection handler must account for contention with workers and shutdown state; prefer simple, easily verifiable policies.

## 11. shutdownNow() and Futures of unstarted tasks

shutdownNow() attempts to interrupt executing workers, stops processing waiting tasks, and returns the list of unstarted Runnables. It is a stronger stop request than shutdown(), yet not a promise that every computation stops immediately.

One point to note: **tasks returned in the list do not necessarily have their Futures automatically transitioned to cancelled**. If a caller holds a Future for an unstarted task, the task no longer being executed does not by itself complete that handle.

~~~java
List<Runnable> neverStarted = executor.shutdownNow();

for (Runnable task : neverStarted) {
    if (task instanceof Future<?>) {
        ((Future<?>) task).cancel(false);
    }
}
~~~

The snippet above handles tasks in the list whose Runnable itself also implements Future, such as FutureTask typically used when submitting through standard implementations. However, not every executor or wrapper guarantees returned tasks can be cast to Future. If the application uses custom task wrappers, either maintain a registry mapping wrappers to Future handles or design the wrapper to implement both Runnable and Future.

A managed shutdown procedure may include:

1. Stop accepting new work with shutdown().
2. Wait for a period so already-accepted tasks finish.
3. If timed out, call shutdownNow().
4. For returned unstarted tasks, cancel the corresponding Future handles.
5. Wait for workers to terminate within a time limit; running tasks must cooperate with interrupts.
6. Report tasks that failed to stop and handle them per operational policy.

Do not assume shutdownNow() means every Future is already done. Inspect each handle or use an explicit task-management mechanism.

## 12. Races among worker dequeue, remove, and cancel

Submit, worker dequeue, remove, and cancel operations can occur concurrently. Therefore, the return value of remove() must be interpreted accurately.

| Moment | What can happen | Appropriate action |
| --- | --- | --- |
| Task still in queue | remove may succeed | Cancel Future then clean queue |
| Worker just took task from queue | remove may return false | Cancel Future; if running, consider interrupt |
| Task is running | remove does not stop worker | Use Future.cancel(true) if wanting to request interrupt |
| Task just finished | cancel usually returns false | Retrieve result or handle exception |
| Task cancelled yet still in queue | Future is terminal, queue still holds wrapper | Call purge or remove |
| Executor shuts down during submit | Rejection handler decides outcome | Ensure handler reports error or terminalizes Future |

Handle-based cancellation pattern:

~~~java
boolean cancelled = future.cancel(true);

// Nếu giữ chính FutureTask được enqueue:
boolean removed = executor.remove(futureTask);

// Có thể dọn các FutureTask cancelled còn sót:
executor.purge();
~~~

Do not use the return value of remove to decide whether to cancel. If remove returns false, the task may have already been taken by a worker, already completed, or left the queue for another reason. The Future still needs to be checked and handled according to its state.

If a Future was returned from a generic submit(), it is not guaranteed to be castable to Runnable for remove. In that case, keeping the Future to cancel and using purge to clear cancelled wrappers from the queue is the proper approach with standard ThreadPoolExecutor.

## 13. get(), timeout, and when are waiters woken?

Future.get() waits for the Future to reach a terminal state. Terminal states include normal completion, exceptional completion, or cancelled. Queue removal is not a terminal state.

| Operation | What happens to a waiting Future.get()? |
| --- | --- |
| Task is run by worker and returns result | Returns result |
| Task is run by worker and throws exception | Throws ExecutionException |
| cancel() succeeds | Throws CancellationException |
| Calling remove(task) only | Keeps waiting if Future is not terminal |
| Calling purge() only | Does not complete non-terminal Futures |
| get(timeout, unit) expires | Throws TimeoutException; Future may still be pending |
| shutdownNow() drains task from queue | Does not automatically guarantee corresponding Future is terminal |

Timeout is a caller wait limit, not an execution deadline and not cancellation. If the caller wants to cancel the task upon timeout, an explicit policy must be written:

~~~java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    future.cancel(true);
    throw e;
}
~~~

After cancelling, the caller must understand the task may still be cleaning up or continuing a section of code that does not cooperate with interrupts. The Future may already report cancelled while the worker has not yet completely exited the task method.

## 14. Cancellation does not guarantee immediate computation stop

cancel(false) and cancel(true) can both transition a Future to cancelled if cancellation succeeds, yet differ in the interrupt request:

- cancel(false) does not request interrupting a running thread. If the task has not started, it can be prevented from running; if the task is already running, computation may continue even though the Future is cancelled.
- cancel(true) requests interrupting the running thread if the Future implementation knows the executing worker. The task must check interrupts or use interruptible blocking operations.
- isDone() and isCancelled() reflect Future state, not absolute proof that the worker has finished cleanup.
- Side effects executed before cancellation do not roll back automatically.

Example task cooperating with interrupts:

~~~java
Runnable work = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            processNextChunk();
        }
    } finally {
        closeCurrentResource();
    }
};
~~~

If processNextChunk() can block, use APIs supporting interrupts or timeouts. When catching InterruptedException, do not ignore it; propagate it or restore the interrupt status and exit. Cancelling a Future is part of the task-control protocol, not a replacement for transactions, rollbacks, or business compensation mechanisms.

## 15. Do not manipulate the work queue directly like a normal submit API

ThreadPoolExecutor.getQueue() exposes the internal queue primarily for monitoring and debugging. Do not use it as a task submission API in place of execute() or submit(), or arbitrarily add/remove tasks without understanding the executor's invariants.

- Use execute()/submit() to submit tasks.
- Use remove(task) when truly needing to remove a specific Runnable.
- Use purge() to clean cancelled Future tasks.
- Use shutdown()/shutdownNow() for executor lifecycle.
- Use the Future handle to cancel and track state.

With ScheduledThreadPoolExecutor, there is a dedicated policy setRemoveOnCancelPolicy to configure removing cancelled tasks from the delay queue. This is an API of ScheduledThreadPoolExecutor, **not a method of regular ThreadPoolExecutor**. Do not confuse the two executor types or assume every pool immediately removes cancelled Futures from the queue automatically.

## 16. Designing a registry to manage tasks and Futures together

In large applications, tasks may be submitted from multiple components and cancelled from another component. If only the Future is kept without knowing the task wrapper in the queue, or only the Runnable is kept without knowing the Future, the cleanup procedure easily misses steps.

One design approach is storing an internal handle containing a business ID and a FutureTask:

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.FutureTask;
import java.util.concurrent.ThreadPoolExecutor;

final class ManagedTasks {
    private final ThreadPoolExecutor executor;
    private final Map<String, FutureTask<?>> tasks =
            new ConcurrentHashMap<>();

    ManagedTasks(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    void submit(String id, Runnable action) {
        FutureTask<Void> task = new FutureTask<>(action, null);
        FutureTask<?> previous = tasks.putIfAbsent(id, task);

        if (previous != null) {
            throw new IllegalArgumentException("Duplicate task id: " + id);
        }

        try {
            executor.execute(task);
        } catch (RuntimeException rejected) {
            tasks.remove(id, task);
            task.cancel(false);
            throw rejected;
        }
    }

    boolean cancel(String id) {
        FutureTask<?> task = tasks.get(id);
        if (task == null) {
            return false;
        }

        boolean cancelled = task.cancel(true);
        executor.remove(task);
        executor.purge();
        return cancelled;
    }
}
~~~

This is an illustrative skeleton for a small registry. A full application also needs to remove entries from the map when tasks finish, decide whether IDs can be reused, log errors, and tie registry lifecycle to the executor. You can extend by subclassing FutureTask and overriding done() to remove the entry, though it must be designed to avoid the callback running before the registry has stored the task.

The main point is that the registry retains **both the identity of the enqueued Runnable and the Future handle**. This makes cancelling, removing, and observing tasks more consistent. Do not rely solely on casting a Future returned from an arbitrary ExecutorService to Runnable.

## 17. Testing scenarios where Futures are dropped from the queue

A test suite should verify Future state and waiter behavior, not merely check queue size.

Important scenarios:

1. **Remove without cancel:** remove returns true, Future is still not done; timed get will throw TimeoutException.
2. **Cancel then remove:** Future transitions to cancelled, get throws CancellationException, queue is cleaned.
3. **Purge:** previously cancelled Futures are removed from the queue; Future state remains cancelled.
4. **DiscardPolicy:** tasks submitted when the queue is full can receive a pending Future.
5. **DiscardOldestPolicy:** the Future of an old task pulled from the queue can still be pending.
6. **CallerRunsPolicy after shutdown:** task is dropped instead of running, Future can remain pending.
7. **AbortPolicy:** submit is rejected with RejectedExecutionException; caller knows task acceptance failed.
8. **shutdownNow:** unstarted tasks are returned; corresponding Futures need to be terminalized per policy.
9. **Remove/dequeue race:** remove may return false because a worker already took the task; cancellation must still be handled.
10. **Cancel(true):** Future can be cancelled before the worker finishes cleanup; verify both Future state and that the task actually exits.

Do not use Thread.sleep() to assume a worker has entered a specific state. Use CountDownLatch, Semaphore, or synchronization mechanisms in tests to control when workers start and drain the queue. Tests should have finite timeouts so the suite does not hang if a Future is forgotten.

## 18. Checklist to avoid hanging Futures

Before using remove, rejection handlers, or shutdown:

1. **Keep the Future handle:** Which caller is responsible for waiting on and cancelling the result?
2. **Know the task wrapper:** Does the queue hold the original Runnable or a FutureTask created by submit?
3. **Distinguish remove and cancel:** If a task is removed from the queue, how will the Future reach a terminal state?
4. **Handle waiters:** Does a thread calling get() receive a result, exception, or CancellationException?
5. **Choose rejection policy:** Does the policy silently drop new tasks or old tasks without cancelling Futures?
6. **Clean the queue:** Once a Future is cancelled, are remove or purge needed to release references?
7. **Handle shutdownNow:** Are the Futures of returned unstarted tasks cancelled?
8. **Cooperate with interrupts:** Do running tasks check interrupts and clean up resources?
9. **Define timeout:** Does timeout only stop waiting or does it trigger cancellation?
10. **Check races:** Could a worker dequeue the task before remove?
11. **Do not depend on internal wrappers:** Do not cast Future to Runnable if the API contract does not guarantee it.
12. **Test waiters:** Are there tests proving Futures do not remain pending indefinitely after every discard path?

One easy rule to remember: **remove changes queue membership; cancel changes Future state; purge clears cancelled Futures from the queue**. When a task with a Future handle is removed or ignored by a rejection handler, the application must explicitly decide how to terminate the handle so every waiting party receives a result, exception, or cancellation instead of waiting indefinitely.
