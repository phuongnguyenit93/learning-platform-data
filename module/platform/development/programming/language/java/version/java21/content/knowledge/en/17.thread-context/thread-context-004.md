# Cleaning Up Data with `remove()` in `finally` When Needed

## Goal

`ThreadLocal` stores a separate value for each thread. This mechanism is useful when multiple processing layers need to read the same context—such as a request ID, current user, or locale—without passing parameters through every method. However, a thread may be reused to run many different tasks. If a task places data into a `ThreadLocal` and finishes without cleaning it up, the next task on the same worker thread may mistakenly read the stale data.

Java provides `ThreadLocal.remove()` to delete the value associated with the `ThreadLocal` on the **current thread**. When data is only meaningful within a single request or task, set the value and clean it up inside `finally` so cleanup runs both on successful completion and when an exception occurs. This lesson explains when `remove()` is needed, how to handle thread pools, nested contexts, virtual threads, and common pitfalls.

## 1. `ThreadLocal` Binds Data to a Thread

Each thread has its own value for a `ThreadLocal` object. Two threads calling `get()` on the same `ThreadLocal` do not necessarily receive the same value:

```java
class ThreadLocalBasicExample {
    private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

    public static void main(String[] args) throws InterruptedException {
        Thread first = Thread.ofPlatform().start(() -> {
            CURRENT_USER.set("alice");
            System.out.println(CURRENT_USER.get()); // alice
        });

        Thread second = Thread.ofPlatform().start(() -> {
            System.out.println(CURRENT_USER.get()); // null
        });

        first.join();
        second.join();
    }
}
```

`CURRENT_USER` is a shared `ThreadLocal` object, yet values are stored separately per thread. Having the first thread set `alice` does not make that value visible to the second thread.

`ThreadLocal` does not automatically propagate context from the calling thread to another thread. If a request sets a value on the request-handling thread and then submits a task to an executor, the task running on a different worker thread will not automatically inherit that value. You must pass the data explicitly or set up the context inside the executing task.

## 2. Why Clean Up in a Thread Pool?

A thread pool reuses worker threads across many tasks. If task A puts a value into a `ThreadLocal` without removing it, task B running later on the same worker can read task A's value.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class ThreadLocalLeakExample {
    private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            Future<?> first = executor.submit(() -> {
                CURRENT_USER.set("alice");
                System.out.println("Task A: " + CURRENT_USER.get());
                // Missing remove(): the worker retains alice after the task finishes.
            });

            first.get();

            Future<?> second = executor.submit(() ->
                    System.out.println("Task B: " + CURRENT_USER.get()));
            second.get(); // May print alice because it is the same worker thread.
        }
    }
}
```

This example intentionally demonstrates the bug: the executor has only one worker, so both tasks run sequentially on the same thread. Task B can read `alice`, even though task B's user is not Alice.

The risk goes beyond displaying wrong data. If `ThreadLocal` holds request context, security principal, tenant ID, or transaction information, stale data can affect the logic of subsequent tasks. If the value holds a large object, it can also prolong memory retention.

## 3. Using `remove()` in `finally`

When a value is meaningful only within a single task, set it before processing and delete it inside `finally`:

```java
class ThreadLocalCleanupExample {
    private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

    static void handleRequest(String userId) {
        CURRENT_USER.set(userId);
        try {
            processRequest();
        } finally {
            CURRENT_USER.remove();
        }
    }

    private static void processRequest() {
        System.out.println("Processing for " + CURRENT_USER.get());
        // Processing layers on the same thread can read CURRENT_USER.
    }
}
```

The `finally` block runs whether the `try` block completes normally or throws an exception. As a result, the value is cleaned up even when `processRequest()` fails.

Placing `remove()` after a `try/catch` without `finally` easily misses abnormal exit paths. Nor should cleanup happen only at the end of the success branch, because an exception can leave the worker holding the old context.

### Clean Up When Tasks Run via an Executor

If a task runs on a worker thread, you must set and remove the `ThreadLocal` directly inside that task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class ExecutorThreadLocalCleanup {
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            String requestId = "req-204";

            executor.submit(() -> {
                REQUEST_ID.set(requestId);
                try {
                    handle();
                } finally {
                    REQUEST_ID.remove();
                }
            });
        }
    }

    private static void handle() {
        System.out.println(REQUEST_ID.get());
    }
}
```

Calling `REQUEST_ID.remove()` on the submitting thread only removes the submitting thread's value; it does not clear the value on the worker thread. Cleanup must happen on the exact thread that set the value.

## 4. Distinguishing `remove()` from `set(null)`

`set(null)` sets the current value to `null`; `remove()` deletes the current thread's entry from the `ThreadLocal`'s internal map. These two operations can behave differently when the `ThreadLocal` is created with `withInitial()`.

```java
class RemoveVersusSetNullExample {
    private static final ThreadLocal<String> CURRENT_USER =
            ThreadLocal.withInitial(() -> "guest");

    public static void main(String[] args) {
        CURRENT_USER.set("alice");
        CURRENT_USER.set(null);
        System.out.println(CURRENT_USER.get()); // null

        CURRENT_USER.set("bob");
        CURRENT_USER.remove();
        System.out.println(CURRENT_USER.get()); // guest
    }
}
```

After `set(null)`, the next `get()` returns `null`; the initial value supplier is not invoked again because the entry still exists. After `remove()`, the next `get()` sees no entry and re-invokes `initialValue()` provided by `withInitial()`.

Therefore, if the goal is to clear a task-scoped value and return the thread to an unbound state, use `remove()`. `set(null)` is only appropriate when `null` is genuinely a value required by the data contract.

## 5. Restoring Previous Context in Nested Scopes

Not every `ThreadLocal` assignment should end with `remove()`. If a nested operation temporarily overrides an outer context, unconditional removal will wipe out the caller's context.

For example, an outer request has trace ID `outer` and invokes a nested operation using trace ID `inner`. When the inner operation finishes, `outer` must be restored:

```java
import java.util.Objects;
import java.util.function.Supplier;

class NestedThreadLocalContext {
    private static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

    static <T> T withTraceId(String traceId, Supplier<T> action) {
        Objects.requireNonNull(traceId, "traceId");
        Objects.requireNonNull(action, "action");

        String previous = TRACE_ID.get();
        TRACE_ID.set(traceId);
        try {
            return action.get();
        } finally {
            if (previous == null) {
                TRACE_ID.remove();
            } else {
                TRACE_ID.set(previous);
            }
        }
    }

    static String currentTraceId() {
        return TRACE_ID.get();
    }

    public static void main(String[] args) {
        withTraceId("outer", () -> {
            System.out.println(currentTraceId()); // outer

            withTraceId("inner", () -> {
                System.out.println(currentTraceId()); // inner
                return null;
            });

            System.out.println(currentTraceId()); // outer is restored
            return null;
        });

        System.out.println(currentTraceId()); // null, no remaining context
    }
}
```

This example follows the convention of not treating `null` as a valid context: `null` means there was no trace ID before entering the current scope. Thus, `finally` calls `remove()` when there was no prior context, and restores the previous value otherwise.

If code always calls `remove()` upon exiting a nested scope, the caller's context is lost. For APIs supporting nested scopes, explicitly design a rule to restore the previous value rather than just deleting it.

## 6. Testing That Values Do Not Leak Between Tasks

You can use a single-worker executor to prove that two tasks reuse the same thread and verify that the second task cannot read the first task's data:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class ThreadLocalCleanupTest {
    private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

    @Test
    void valueIsRemovedBeforeWorkerRunsNextTask() throws Exception {
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            Future<String> first = executor.submit(() -> {
                CURRENT_USER.set("alice");
                try {
                    return CURRENT_USER.get();
                } finally {
                    CURRENT_USER.remove();
                }
            });

            Future<String> second = executor.submit(CURRENT_USER::get);

            assertEquals("alice", first.get());
            assertNull(second.get());
        }
    }
}
```

This test verifies the observable outcome from the second task, not merely that `remove()` was invoked. Because the executor uses a single worker, the second task runs on the same thread after the first; if `remove()` is omitted, the `assertNull` assertion fails.

You should also add a test for the exception path: set a value, throw an exception during processing, and submit a subsequent task to confirm the value was still cleaned up. This verifies that cleanup actually resides in `finally`.

## 7. `ThreadLocal` and Virtual Threads

Virtual threads also support `ThreadLocal`. However, distinguish their lifecycle from that of pool worker threads:

- Platform threads in a pool are typically reused for many tasks. Task-scoped values must be cleaned up before the worker picks up the next task.
- A virtual thread is usually created for a single task and terminates when the task finishes, so the same virtual thread is not reused for subsequent tasks under this model.
- Within a long-lived virtual thread, `ThreadLocal` retains its value until replaced, removed, or the thread ends. `remove()` is useful if the context is no longer needed before the thread terminates.
- Creating a huge number of virtual threads with many `ThreadLocal`s holding large objects can significantly increase memory usage.

Do not rely on `ThreadLocal` assuming data will automatically propagate to all virtual threads or child tasks. When spawning new tasks, specify clearly whether context should be passed via parameters, a framework context-propagation mechanism, or an API suited to the shared scope.

## 8. When Should You Use Another Context Mechanism?

`ThreadLocal` is suitable when data is genuinely bound to the current thread and has clear cleanup rules. If the goal is simply to pass immutable data within a bounded call scope, `ScopedValue` is a more modern option on JDKs where the API is stable.

Version note: in Java 21, `ScopedValue` is a preview API, requiring preview features to be enabled at compile and runtime. This API was finalized in Java 25. Therefore, for code that must run properly on Java 21, do not use `ScopedValue` as a stable Java 21 API; when upgrading to a JDK version where it is final, you can revisit replacing read-only context with scoped values.

Choosing a mechanism should be based on the characteristics of the data:

| Need | Suitable Approach |
|---|---|
| Mutable value bound to the current thread, updated during processing | `ThreadLocal`, with explicit cleanup or restoration |
| Read-only context with nested scopes needing controlled sharing | `ScopedValue` on a JDK with the final API; Java 21 only has preview |
| Passing data across executors or asynchronous boundaries | Explicit context passing or framework-supported propagation |
| Holding long-lived business data | Objects or stores with explicit lifecycles; do not use `ThreadLocal` for long-term storage |

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not calling `remove()` on reused worker threads | Later tasks can read the previous task's context | Put `remove()` in `finally` of the task owning the value |
| Calling `remove()` on the task-submitting thread | Fails to remove the value on the worker thread | Clean up on the same thread that called `set()` |
| Cleaning up only on success | Exceptions leave stale values behind | Use `try/finally` |
| Using `set(null)` intending to delete the entry | The entry remains and `withInitial()` does not re-run | Use `remove()` when you need to clear the binding |
| Unconditionally removing in nested scopes | Loses the caller's context | Save and restore the previous value |
| Assuming `ThreadLocal` propagates across executors | Workers may not receive the request context | Pass explicitly or set context inside the task |
| Keeping large objects in `ThreadLocal` longer than needed | Prolongs memory retention | Clean up immediately when the usage scope ends |

## 10. `ThreadLocal` Cleanup Checklist

When reviewing a `ThreadLocal`, check:

1. Is the value thread-scoped or only meaningful within a single task/request?
2. Is the thread reused by an executor or server worker?
3. Do all exit paths from processing execute cleanup?
4. Is `remove()` called on the same thread that set the value?
5. Are there nested scopes requiring restoration of the previous value?
6. Is `set(null)` being confused with deleting the entry?
7. Does the context cross executor or asynchronous callback boundaries, and is the propagation mechanism clear?
8. With virtual threads, are large objects kept in `ThreadLocal` longer than necessary?
9. Would read-only data be better served by `ScopedValue` on a JDK that supports the final API?

## Conclusion

`ThreadLocal.remove()` should be used whenever a value is meaningful only within a task or request scope and the thread may go on to execute other work. Put cleanup in `finally` to cover both normal and exception paths, and always invoke it on the same thread that stored the value. For nested contexts, restore the previous value instead of clearing unconditionally. Virtual threads also support `ThreadLocal`, but they do not automatically propagate context across task boundaries and can still retain data for the lifetime of the thread. When read-only context with clear scoping is needed, consider `ScopedValue` on a JDK with the final API; in Java 21 specifically, that API remains in preview.
