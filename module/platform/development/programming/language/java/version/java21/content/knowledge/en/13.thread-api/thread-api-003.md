# Creating Unstarted Threads with `unstarted()` and Starting Them with `start()`

## Objectives

In Java 21, `Thread.Builder` lets you configure a thread and create an unstarted thread object using `unstarted(Runnable)`. When you want the task to actually execute, the program calls `start()` on that `Thread` object.

Separating creation from startup lets an application prepare the thread name, thread type, and required settings before allowing the task to run. This approach applies to both platform threads and virtual threads. This lesson covers the thread lifecycle, the differences among `unstarted()`, `start()`, and `run()`, and the rules to follow when starting threads.

## 1. Two Steps: Creating a Thread and Starting a Thread

A thread created with `Thread.Builder.unstarted(task)` is in the `NEW` state. At this point, the task is attached to the thread but has not yet executed.

```java
class UnstartedThreadExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform()
                .name("report-worker")
                .unstarted(() -> System.out.println("Generating report"));

        System.out.println(worker.getState()); // NEW

        worker.start();
        worker.join();
    }
}
```

Steps in the example:

1. `Thread.ofPlatform()` obtains a builder for creating a platform thread.
2. `name("report-worker")` configures the thread's name.
3. `unstarted(...)` creates the `Thread` object and binds the task without starting it.
4. `getState()` returns `NEW` because `start()` has not been called yet.
5. `start()` asks the JVM to start the new thread to execute the task.
6. `join()` waits for the thread to finish before the `main` method continues.

Key takeaway: `unstarted()` does not execute the task immediately. The task only begins when the program calls `start()` on the returned thread.

## 2. Using `Thread.Builder.unstarted()`

`Thread.Builder` is the API for configuring thread creation. Java 21 provides two primary builders:

- `Thread.ofPlatform()` returns `Thread.Builder.OfPlatform` for creating platform threads.
- `Thread.ofVirtual()` returns `Thread.Builder.OfVirtual` for creating virtual threads.

Both builders provide `unstarted(Runnable task)`, which returns an unstarted `Thread` object. You can configure the builder before calling this method, such as setting a name or configuring an `UncaughtExceptionHandler`.

```java
class ConfigureBeforeStartExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform()
                .name("invoice-worker")
                .uncaughtExceptionHandler((thread, error) ->
                        System.err.println(thread.getName() + ": " + error))
                .unstarted(() -> processInvoice());

        // The thread is not running yet; other preparation steps can run here.
        System.out.println(worker.getName());  // invoice-worker
        System.out.println(worker.getState()); // NEW

        worker.start();
        worker.join();
    }

    private static void processInvoice() {
        System.out.println("Processing invoice");
    }
}
```

The builder describes how the thread will be created. Once `unstarted()` is called, the program receives a concrete `Thread` object and can decide when to start it with `start()`.

## 3. Starting with `Thread.start()`

`start()` is a method on the `Thread` object. When called, it transitions the thread from the unstarted state into its execution lifecycle. The JVM schedules the thread and invokes its `run()` method on the new thread.

```java
class StartThreadExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform().unstarted(() -> {
            System.out.println("Task running on: "
                    + Thread.currentThread().getName());
        });

        worker.start();
        System.out.println("main continues working");

        worker.join();
        System.out.println("worker has finished");
    }
}
```

`start()` does not wait for the task to complete. After calling `start()`, the calling thread can continue running while the worker is scheduled independently by the JVM. The order between the `main continues...` line and the line printed by the worker is not guaranteed; the output depends on execution scheduling.

If you need to wait for the task to complete before proceeding, call `join()`. `join()` is a waiting operation, whereas `start()` is a startup operation; the two methods serve different needs.

## 4. Distinguishing `unstarted()`, `start()`, and `run()`

The three methods have distinct roles:

| Method | Called on | Behavior |
|---|---|---|
| `unstarted(task)` | `Thread.Builder` | Creates a thread object in the `NEW` state with the task attached, without running it |
| `start()` | `Thread` object | Starts a new thread; the JVM executes `run()` on that thread |
| `run()` | `Thread` object | Calls the `run()` method directly on the current thread without creating a new thread |

The following example illustrates the difference between `run()` and `start()`:

```java
class RunVersusStartExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform().unstarted(() ->
                System.out.println("Running on "
                        + Thread.currentThread().getName()));

        worker.run();
        System.out.println(worker.getState()); // Still NEW

        worker.start();
        worker.join();
    }
}
```

The first `worker.run()` call executes the task immediately on the calling thread, usually `main`; it does not change the `worker` object's state to started. Afterward, `worker.start()` still launches a new thread, and the task executes once more on that thread.

Therefore, when the goal is to run concurrently on a separate thread, you must call `start()`. Calling `run()` directly is not a substitute for `start()`.

## 5. Thread Lifecycle and States

A thread object has states represented by `Thread.State`:

| State | Meaning |
|---|---|
| `NEW` | Created, but `start()` has not yet been called |
| `RUNNABLE` | Executing in the JVM or ready to be scheduled CPU time by the operating system |
| `BLOCKED` | Waiting to acquire a monitor lock to enter or re-enter a `synchronized` block |
| `WAITING` | Waiting indefinitely for another thread to perform an action |
| `TIMED_WAITING` | Waiting for a bounded period of time |
| `TERMINATED` | Has finished executing |

The simplified flow of a thread is typically:

```mermaid
stateDiagram-v2
    [*] --> NEW: unstarted(task)
    NEW --> RUNNABLE: start()
    RUNNABLE --> WAITING: wait indefinitely
    RUNNABLE --> TIMED_WAITING: sleep or timed wait
    RUNNABLE --> BLOCKED: wait for monitor lock
    WAITING --> RUNNABLE: woken up
    TIMED_WAITING --> RUNNABLE: timeout elapsed or woken up
    BLOCKED --> RUNNABLE: monitor lock acquired
    RUNNABLE --> TERMINATED: run() ends
    TERMINATED --> [*]
```

The diagram only illustrates a subset of common state transitions. A thread can move back and forth among `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` during execution. When the task finishes, the thread transitions to `TERMINATED` and cannot be started again.

Do not rely on reading `getState()` immediately after `start()` to determine how far the task has progressed. The thread may not yet be scheduled, may be running, or may have already terminated before the calling thread observes its state.

## 6. A Thread Can Only Be Started (`start()`) Once

A `Thread` object can only be started once. Calling `start()` a second time on the same object causes Java to throw `IllegalThreadStateException`.

```java
class StartOnlyOnceExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform().unstarted(
                () -> System.out.println("Running"));

        worker.start();
        worker.join();

        // worker.start(); // IllegalThreadStateException
    }
}
```

This rule still holds after the thread has reached the `TERMINATED` state. You cannot reuse the same `Thread` object to run the task again. If you need to perform the work again, create a new thread object:

```java
class CreateNewThreadForRetry {
    static Thread newWorker(Runnable task) {
        return Thread.ofPlatform().unstarted(task);
    }

    public static void main(String[] args) throws InterruptedException {
        Thread first = newWorker(() -> System.out.println("First run"));
        first.start();
        first.join();

        Thread second = newWorker(() -> System.out.println("Second run"));
        second.start();
        second.join();
    }
}
```

Each run uses a new `Thread` object. For applications that need to execute many tasks under a centralized lifecycle, `ExecutorService` is usually more suitable than creating and managing individual threads manually.

## 7. Creating an Unstarted Virtual Thread Before Starting It

`unstarted()` also works with virtual threads. This is useful when you want to prepare a task first and decide later when it should begin:

```java
class UnstartedVirtualThreadExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual()
                .name("remote-call")
                .unstarted(() -> {
                    System.out.println("Virtual thread: "
                            + Thread.currentThread());
                });

        System.out.println(worker.isVirtual()); // true
        System.out.println(worker.getState());  // NEW

        worker.start();
        worker.join();
    }
}
```

A virtual thread is still a `Thread` object and likewise requires `start()` to begin executing if created with `unstarted()`. The difference lies in how the JVM schedules it: a virtual thread runs on a carrier platform thread managed by the JVM. Virtual threads are always daemon threads and cannot have a custom priority set like platform threads.

If you do not need to delay the start time, you can use `Thread.ofVirtual().start(task)` to create and start a virtual thread in a single step. This lesson uses `unstarted()` to clearly demonstrate the boundary between preparation and execution.

## 8. How Do `Thread.Builder.start(task)` and `Thread.start()` Differ?

`Thread.Builder` also has a `start(Runnable task)` method. This method creates a thread from the builder and starts it immediately, returning the started `Thread` object. By contrast, `unstarted(task)` only creates the thread; the program must call `Thread.start()` afterward.

```java
class BuilderStartComparison {
    public static void main(String[] args) throws InterruptedException {
        Thread createdOnly = Thread.ofPlatform()
                .name("delayed-worker")
                .unstarted(() -> System.out.println("Runs after calling start()"));

        // Preparation or start-time decision can happen here.
        createdOnly.start();

        Thread createdAndStarted = Thread.ofPlatform()
                .name("immediate-worker")
                .start(() -> System.out.println("Builder started the task"));

        createdOnly.join();
        createdAndStarted.join();
    }
}
```

| Call | When the task starts |
|---|---|
| `builder.unstarted(task)` then `thread.start()` | Decided by the program after creating the thread |
| `builder.start(task)` | Starts immediately within the builder call |

Choose `unstarted()` when you need to delay, store, or hand off the thread object before starting it. Choose `builder.start(task)` when no separate preparation window is needed and you want to create and run immediately.

## 9. Memory Visibility Relationship When Calling `start()`

The Java Memory Model specifies that every action occurring prior to a `Thread.start()` call has a *happens-before* relationship with actions in the new thread. This guarantees that data prepared before starting is visible to the new thread under Java's memory rules.

```java
class StartVisibilityExample {
    private static String message;

    public static void main(String[] args) throws InterruptedException {
        message = "Prepared data";

        Thread worker = Thread.ofPlatform().unstarted(() ->
                System.out.println(message));

        worker.start();
        worker.join();
    }
}
```

Assigning `message` occurs before `start()`, so that action happens-before actions in the worker. In the example, the worker sees the value assigned before it started.

`start()` does not automatically protect concurrent reads/writes that occur after the thread is already running. If multiple threads access and update mutable state together, you still need `synchronized`, `volatile`, locks, atomic variables, or an appropriate synchronization mechanism.

## 10. Handling Interrupts and Errors in Tasks

`start()` does not propagate task results or exceptions back to the calling thread. If a task is interrupted while waiting, code running on the worker must decide how to handle it. For methods that can throw `InterruptedException`, do not swallow the interrupt signal:

```java
class InterruptAwareWorker {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform().unstarted(() -> {
            try {
                performWork();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Worker received stop request");
            }
        });

        worker.start();
        worker.join();
    }

    private static void performWork() throws InterruptedException {
        Thread.sleep(1_000);
    }
}
```

If a task throws an unhandled exception, that thread terminates and the JVM invokes the `UncaughtExceptionHandler` if one is configured. The exception is not automatically rethrown on the thread that called `start()`. For tasks requiring structured collection of results and errors, consider `Future` and `ExecutorService` instead of manually passing results between threads.

## 11. Checklist When Using `unstarted()` and `start()`

Before starting a thread, check:

1. Did you choose the right thread type: platform or virtual?
2. Did you configure the required name and exception handler on the builder?
3. Is the task ready and is the required data prepared before `start()`?
4. Is there a single place responsible for calling `start()` on that thread object?
5. If waiting for completion is required, are you using `join()` or an appropriate task management mechanism?
6. Does the task handle interrupts and exceptions according to the application's contract?
7. Are you confusing calling `run()` directly with starting a new thread?
8. Are you attempting to restart a thread object that has already been started or has terminated?

## Conclusion

`Thread.Builder.unstarted(task)` creates a thread object in the `NEW` state without executing the task. When ready to begin, call `Thread.start()`; the JVM schedules the new thread to run independently. This rule applies to both platform threads and virtual threads in Java 21. Distinguish `Thread.start()` from `Thread.run()` and `Thread.Builder.start(task)`, remember that a thread object can only be started once, and use `join()` when you need to wait for the task to finish.
