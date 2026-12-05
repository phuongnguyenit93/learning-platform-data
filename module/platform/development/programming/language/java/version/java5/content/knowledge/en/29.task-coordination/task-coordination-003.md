# await, countDown, and Latch Memory Guarantees

## 1. What is CountDownLatch used to coordinate?

In a multithreaded program, sometimes a thread needs to wait for a group of tasks or an event to complete before continuing. For example:

- The main thread waits for three workers to finish processing data.
- Workers wait until the application finishes preparing configuration before starting.
- An aggregation step waits for all subtasks to complete.
- A test waits for threads to reach a specific point before proceeding.

`CountDownLatch` in `java.util.concurrent` provides coordination via a decrementing counter. A latch is created with an initial count. Each call to `countDown()` decrements the count by one; threads calling `await()` wait until the count reaches 0.

Two main operations:

- **`countDown()`:** reports that a piece of work or an event has completed; this operation does not wait.
- **`await()`:** blocks the calling thread until the count reaches 0, or the thread is interrupted.

CountDownLatch was introduced in Java 5 and remains a standard, useful utility for task coordination in modern Java. It is a one-shot latch: once it reaches 0, it cannot be reset for a subsequent round.

## 2. How the counter works

Suppose we create a latch with a count of 3:

~~~text
Khởi tạo: count = 3

Worker A gọi countDown()  -> count = 2
Worker B gọi countDown()  -> count = 1
Worker C gọi countDown()  -> count = 0

Các luồng đang await() được phép tiếp tục.
~~~

Key rules:

- The initial count must be non-negative; passing a negative number to the constructor throws `IllegalArgumentException`.
- A count of 0 means the latch is open from the start; `await()` returns immediately.
- `countDown()` decrements the count if the count is still greater than 0.
- Once the count is 0, subsequent `countDown()` calls make no state change.
- `countDown()` does not wait for other threads and does not require the calling thread to hold a lock.
- Any thread can call `countDown()`; the latch does not tie a specific count to a specific thread.

CountDownLatch only tracks the number of decrements; it does not know which worker finished and does not verify whether the work succeeded or failed.

## 3. await() waits until count equals 0

Basic usage:

~~~java
CountDownLatch done = new CountDownLatch(3);

// Luồng điều phối:
done.await();
System.out.println("Tất cả tín hiệu hoàn tất đã đến");
~~~

`await()` can wait indefinitely if not enough `countDown()` calls occur. It returns normally when the count reaches 0.

If the waiting thread is interrupted, `await()` throws `InterruptedException`. In that case, the calling thread does not proceed as if the latch opened; the caller must handle the cancellation or shutdown request according to application policy.

A latch can have multiple waiters. When the count reaches 0, all waiting waiters are unblocked to proceed. Waiters still need CPU scheduling; the latch does not guarantee they all run at the exact same instant.

## 4. countDown() signals completion without waiting

`countDown()` does not block waiting for the latch to open. A worker simply reports that a piece of work has reached completion:

~~~java
final CountDownLatch done = new CountDownLatch(2);

Runnable worker = new Runnable() {
    @Override
    public void run() {
        try {
            performWork();
        } finally {
            done.countDown();
        }
    }
};
~~~

If the initial count is 2, two calls to `countDown()` open the latch. The first worker does not have to wait for the second worker to call `countDown()`.

Place `countDown()` in `finally` when the count means "the task has finished", regardless of success or failure. If called only on success, a failing task can prevent the latch from ever reaching 0 and leave the coordinator thread waiting forever.

If business logic needs to count successful tasks separately, store results or a separate success counter; do not treat latch completion as a success counter.

## 5. Fan-out / fan-in pattern

A common pattern:

1. The coordinator thread creates multiple tasks.
2. The tasks run independently.
3. Each task calls `countDown()` upon finishing.
4. The coordinator thread calls `await()` to wait for the entire group.

~~~text
                 Coordinator
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
        Task A      Task B      Task C
          |           |           |
       countDown  countDown   countDown
          |           |           |
          +-----------+-----------+
                      |
                  count = 0
                      |
                      v
              Coordinator tiếp tục
~~~

This is fan-out/fan-in: splitting work across multiple branches and then converging at a synchronization point.

CountDownLatch does not create threads or submit tasks itself. It only coordinates threads already started via Thread, ExecutorService, or another mechanism.

## 6. Example: waiting for multiple workers to finish

This example uses ExecutorService to run three independent tasks. Each task writes its result to its own slot and decrements the latch in `finally`.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class WorkerCompletionDemo {
    private static String compute(int index) throws Exception {
        return "result-" + index;
    }

    public static void main(String[] args) throws InterruptedException {
        final int taskCount = 3;
        final CountDownLatch done = new CountDownLatch(taskCount);
        final String[] results = new String[taskCount];
        final Exception[] failures = new Exception[taskCount];

        ExecutorService pool = Executors.newFixedThreadPool(taskCount);

        try {
            for (int i = 0; i < taskCount; i++) {
                final int index = i;

                pool.execute(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            results[index] = compute(index);
                        } catch (Exception ex) {
                            failures[index] = ex;
                        } finally {
                            done.countDown();
                        }
                    }
                });
            }

            pool.shutdown();

            boolean completed = done.await(30, TimeUnit.SECONDS);
            if (!completed) {
                pool.shutdownNow();
                throw new IllegalStateException("Timed out waiting for workers");
            }

            // Chỉ đọc sau khi latch đã về 0.
            for (int i = 0; i < taskCount; i++) {
                if (failures[i] != null) {
                    System.err.println("Task " + i + " failed: " + failures[i]);
                } else {
                    System.out.println(results[i]);
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            pool.shutdown();
        }
    }
}
~~~

In the example, each task writes to its own index so no two workers modify the same array element. Workers write their result or error before calling `countDown()`. The coordinator only reads the arrays after `await()` returns successfully because the count has reached 0.

In real systems, handle the case where a task is rejected on submission. If a task is not accepted while the latch still counts that task, the count will not reach 0. When submission fails, the caller must stop the wait flow, handle already-accepted tasks, and shut down the executor according to an explicit policy.

## 7. Using a latch as a start gate

CountDownLatch can also keep workers waiting until the coordinator thread signals the start.

~~~java
final CountDownLatch start = new CountDownLatch(1);

Runnable worker = new Runnable() {
    @Override
    public void run() {
        try {
            start.await();
            performWork();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
};

// Khởi chạy các worker trước.
// Sau khi chuẩn bị xong tài nguyên:
start.countDown();
~~~

Because the initial count is 1, every worker calling `await()` waits. A single `countDown()` by the coordinator brings the count to 0 and opens the latch for all waiters.

A start gate is useful to:

- Start a group of workers concurrently after a preparation step.
- In benchmarks, ensure threads are ready before beginning measurement.
- In tests, coordinate threads to reach the same point before triggering contention.

This is still a one-time signal. If you need multiple reusable start/stop rounds, choose a cyclic synchronization utility or create a new latch for each round.

## 8. Memory relationship: happens-before across countDown and await

CountDownLatch does more than counting. It also provides an important memory consistency guarantee:

**Actions in a thread prior to calling `countDown()` happen-before actions following a successful `await()` by another thread after the count reaches 0.**

This means data written by a worker before `countDown()` is published to the coordinator thread after that thread successfully returns from `await()`.

Example:

~~~java
final String[] result = new String[1];
final CountDownLatch done = new CountDownLatch(1);

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        result[0] = "ready";
        done.countDown();
    }
});

worker.start();
done.await();

System.out.println(result[0]); // ready
~~~

The worker writes `result[0]` before calling `countDown()`. The main thread reads only after `await()` returns successfully. The happens-before relationship guarantees the main thread sees the prior write under the Java Memory Model.

With a latch counting multiple workers, each worker must write its data before its corresponding `countDown()`. Once the count reaches 0 and `await` succeeds, the coordinator thread can read the results published under this protocol.

## 9. A latch publishes data; it does not make all data thread-safe

The happens-before guarantee has a well-defined scope: actions prior to `countDown()` are published to actions following a corresponding successful `await()`.

It does not mean:

- Mutable objects automatically become thread-safe.
- Two workers can modify the same object concurrently without synchronization.
- Data modified after `countDown()` is automatically safe as well.
- The coordinator thread is allowed to read results before the latch reaches 0.
- The latch creates a transaction across multiple operations or external systems.

Unsafe example:

~~~java
final List<String> shared = new ArrayList<String>();
final CountDownLatch done = new CountDownLatch(2);

// Hai worker cùng gọi shared.add(...) mà không có đồng bộ.
~~~

CountDownLatch does not protect the ArrayList structure while two workers modify it concurrently. Having each worker call `countDown()` afterward cannot fix a race that already happened during `add`.

Protect data while workers access it concurrently using locks, concurrent collections, or dedicated ownership design. A latch is only a convergence and result-publication point after work completes.

## 10. await(timeout, unit): bounded waiting

Timed overload:

~~~java
boolean completed = done.await(5, TimeUnit.SECONDS);

if (completed) {
    System.out.println("Latch đã mở");
} else {
    System.out.println("Hết thời gian chờ, count có thể vẫn lớn hơn 0");
}
~~~

Return value:

- `true`: the count reached 0 before timeout.
- `false`: the deadline expired before the latch opened.

Timed await helps the coordinator thread avoid waiting indefinitely. However, timeout only ends the caller's wait; it **does not cancel workers**, does not call `shutdownNow()`, and does not decrement the count for unfinished tasks.

After a timeout, workers can continue running and call `countDown()` later. If the caller wants to stop the work, it must send an explicit cancellation request via `Future.cancel`, interrupt, `shutdownNow`, or an application cancellation mechanism.

Do not read mutable results that workers are still writing just because timed await returned false. Without latch completion, there is no guarantee all workers have published their data.

## 11. Interruption when calling await

Both `await()` and `await(timeout, unit)` can throw `InterruptedException`. This allows a waiting thread to respond to a stop request.

~~~java
try {
    done.await();
    continueAfterWorkers();
} catch (InterruptedException ex) {
    // Chọn một chính sách: truyền tiếp, hủy công việc hoặc khôi phục cờ.
    Thread.currentThread().interrupt();
    cancelRemainingWork();
}
~~~

When `InterruptedException` is thrown, the interrupt status has typically been cleared. If the current layer does not propagate the exception upward and wants to preserve the signal for callers, restore it using `Thread.currentThread().interrupt()`.

In methods that can declare `throws InterruptedException`, it is usually better to propagate the exception so the caller decides the cancellation policy. Do not catch and ignore it and then continue waiting indefinitely.

Unlike `Condition.await()`, CountDownLatch is not tied to a Lock that the caller must reacquire before handling the interrupt. The latch is an independent synchronizer; you do not need to acquire/unlock an external lock to call `await()`.

## 12. Counting completion vs. counting success

A common design mistake is calling `countDown()` only when a task succeeds:

~~~java
try {
    performWork();
    done.countDown(); // Nếu performWork ném exception, dòng này không chạy.
} catch (Exception ex) {
    logFailure(ex);
}
~~~

If the task fails, the latch receives no signal and the coordinator thread can wait forever.

If the latch means "every task has finished", decrement the count in `finally`:

~~~java
try {
    performWork();
    successes.incrementAndGet();
} catch (Exception ex) {
    failures.add(ex);
} finally {
    done.countDown();
}
~~~

In this pattern, the latch signals all tasks have finished; a separate counter or list tracks the number of successes and failures. Once `await` returns, the coordinator inspects the outcome and decides the next step.

If business logic needs to wait for "N successful tasks", design dedicated conditions and retry/failure policies. CountDownLatch does not understand success or failure by itself.

## 13. countDown calls must match the initial count

Suppose a latch is created with count 5, but only four tasks are actually submitted. If there is no handling path for the fifth task, the latch will never reach 0.

Conversely, if one task calls `countDown()` twice, the latch can open before all work finishes.

Establish clear invariants:

- Every unit of work included in the count must have exactly one path that decrements the count.
- Every termination path of that unit, including errors or cancellation, must be handled according to policy.
- Do not decrement the count for unregistered tasks if doing so breaks the latch's meaning.
- If submission fails, do not keep awaiting as if every task had been accepted.

For example, with N successfully submitted tasks, the initial count is N and each task decrements once in `finally`. If submitting a task fails, the caller should switch to an error/cancellation branch rather than waiting for N countdowns that can never occur.

CountDownLatch does not detect extra or missing countdowns by task identity. That is the application protocol's responsibility.

## 14. getCount is for observation only

`getCount()` returns the current count as a `long`:

~~~java
long remaining = done.getCount();
System.out.println("Còn " + remaining + " tín hiệu");
~~~

This method is useful for logging, metrics, and diagnostics. However, do not use it as a check-then-act mechanism:

~~~java
if (done.getCount() > 0) {
    // Không thể suy ra trạng thái sẽ giữ nguyên sau lần đọc này.
}
~~~

Another thread can call `countDown()` immediately after `getCount()` returns. Therefore, the value only reflects a point-in-time observation; it does not replace `await()` and does not form an atomic condition with the next action.

Use `await()` for synchronization; use `getCount()` to observe progress.

## 15. CountDownLatch cannot be reset

Once the count reaches 0, the latch remains permanently open. Calling `countDown()` again does not close it and the count cannot be set back to its initial value.

If you need a mechanism usable across multiple rounds:

| Need | Appropriate utility |
| --- | --- |
| Wait once for a group of tasks to finish | CountDownLatch |
| Fixed group of threads meeting at each phase with a reusable barrier | CyclicBarrier |
| Multi-phase coordination with dynamic party registration or deregistration | Phaser |
| Wait for the result of a specific task | Future |
| Combine multiple asynchronous stages and results | CompletableFuture (Java 8+) |

Do not create a shared CountDownLatch expecting it to reset automatically after each request. Create a new latch per batch of work or use an appropriate cyclic synchronizer.

CyclicBarrier and Phaser are not drop-in replacements for every latch; each utility has different semantics regarding party counts, phases, and behavior when one side fails.

## 16. CountDownLatch vs. Future and ExecutorService

CountDownLatch only signals that a counting condition has completed. It does not carry task results and does not store task exceptions automatically.

| Capability | CountDownLatch | Future |
| --- | --- | --- |
| Wait for completion | Yes | Yes |
| Retrieve return value | No | Yes via get() |
| Observe task exceptions | Not automatically | Yes via ExecutionException |
| Cancel task | No | Yes via cancel() |
| Wait for a group of tasks | Possible via count | Requires combining multiple Futures or another API |
| Signal a general event | Suitable | Not primary purpose |

You can use CountDownLatch to wait for multiple tasks while storing results/errors in a separate structure. If each task has an independent result and the caller needs per-task cancellation or exception handling, Future is usually the better abstraction.

Java 8+ provides `CompletableFuture.allOf(...)` to coordinate completion of multiple stages and continue with callbacks/stages. This is a useful option in asynchronous pipelines; CountDownLatch remains suitable when a simple synchronous blocking point is needed.

## 17. Example: testing coordination between two threads

CountDownLatch helps write deterministic tests instead of relying on `Thread.sleep()` and hoping threads run at the right time.

~~~java
import java.util.concurrent.CountDownLatch;

public class LatchCoordinationTest {
    public static void main(String[] args) throws InterruptedException {
        final CountDownLatch ready = new CountDownLatch(2);
        final CountDownLatch start = new CountDownLatch(1);

        Runnable worker = new Runnable() {
            @Override
            public void run() {
                ready.countDown();

                try {
                    start.await();
                    performConcurrentStep();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        };

        Thread first = new Thread(worker, "worker-1");
        Thread second = new Thread(worker, "worker-2");

        first.start();
        second.start();

        ready.await();   // Cả hai worker đã đến điểm chờ.
        start.countDown(); // Mở cổng để cả hai tiếp tục.

        first.join();
        second.join();
    }
}
~~~

The `ready` latch confirms both workers reached the readiness point. The `start` latch holds both until main sends the signal. `join()` waits for both threads to finish completely.

In real tests, place timeouts on wait points so failures do not hang the test suite indefinitely. CountDownLatch assists coordination, but the test still needs to capture worker errors and report them to the main test thread.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating count larger than tasks that can finish | await may wait forever | Count the exact number of registered units |
| Only calling countDown on success | Failing task prevents latch from reaching 0 | Place countdown in finally when counting completion |
| Calling countDown multiple times for one task | Latch can open too early | Decrement only once per unit of work |
| Thinking countDown waits for other workers | Misunderstanding execution flow | countDown only decrements count, does not block |
| Thinking latch creates or manages threads | Tasks do not run automatically | Submit tasks via executor or start threads explicitly |
| Thinking await timeout cancels workers | Workers keep running after timeout | Send cancellation/interrupt explicitly |
| Reading results when timed await returns false | Other workers may still be writing | Read completed snapshot only after proper synchronization |
| Using latch to determine task success | Count only indicates countdowns | Store results and errors separately |
| Using getCount as synchronization condition | Value can change right after reading | Use await to wait |
| Expecting latch to reset after opening | Later rounds no longer wait | Create a new latch or use CyclicBarrier/Phaser |
| Thinking latch makes all objects thread-safe | Races within objects can still happen | Protect data while it is shared |
| Not handling interrupt | Waiting thread is hard to stop on demand | Propagate or restore interrupt |

## 19. Practice exercises

**Exercise 1 — Fan-out/fan-in.** Create a latch with count 4 and run four tasks using ExecutorService. Have each task write its result to its own index and call `countDown` in `finally`. The main thread awaits and aggregates results after the latch opens.

**Exercise 2 — Start gate.** Create a latch with count 1, start multiple workers, and have all call `await`. Once they are recorded as ready, main calls `countDown` once. Observe all workers being released together.

**Exercise 3 — Memory visibility.** A worker writes an array element before `countDown`. Main reads it only after a successful `await`. Explain the happens-before relationship and why no separate `volatile` is needed for that element in this protocol if there are no other concurrent writes.

**Exercise 4 — Failing task.** Make a task throw an exception. Compare placing countdown after the processing statement with placing countdown in `finally`. Design a way to store errors so main knows the task finished but failed.

**Exercise 5 — Timed await.** Create a latch with count 2 but have only one worker count down. Call `await` with a timeout and verify it returns `false`. Then have the remaining worker count down and call `await` again.

**Exercise 6 — Interrupt.** Have main await the latch and then interrupt main from another thread. Handle `InterruptedException` in two ways: propagating it and restoring the interrupt flag when transitioning to a cancellation state.

**Exercise 7 — Choosing a synchronizer.** For problems involving waiting once for a group of tasks to finish, multiple threads synchronizing across multiple phases, and waiting for an individual task's result, choose among CountDownLatch, Phaser/CyclicBarrier, or Future. Explain differences in lifecycle and results.

## 20. Takeaways

- CountDownLatch initializes with a non-negative count; each `countDown()` decrements the count if it is greater than 0.
- `await()` blocks until the count reaches 0; once opened, all waiters can proceed.
- `countDown()` does not block and does not require holding a lock; it only signals that an event unit reached its countdown point.
- CountDownLatch is one-shot and cannot be reset; create a new latch for a new round of work.
- Place `countDown()` in `finally` if the latch represents task completion, while storing success/failure separately.
- Timed `await` returns `false` on expiration; timeout does not cancel workers and does not allow assuming all results are complete.
- Actions before `countDown()` happen-before actions after a successful `await()` once the count reaches 0; this is the latch's key data publication guarantee.
- A latch does not make mutable objects thread-safe and does not protect concurrent updates occurring before the countdown.
- `getCount()` is for observation, not a substitute for `await` as a synchronization mechanism.
- Use CountDownLatch for one-time coordination; use Future for task results/cancellation and CyclicBarrier or Phaser when multiple phases are needed.
