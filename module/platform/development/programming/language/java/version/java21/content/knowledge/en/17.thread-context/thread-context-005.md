# InheritableThreadLocal and the Risk of Unintended Context Copying

`InheritableThreadLocal<T>` allows a child thread to receive a context value from its parent thread at the time the child thread is created. This mechanism is useful when passing a small piece of information along a parent–child relationship, but it can introduce subtle bugs if the value is a mutable object, threads are long-lived, or an executor reuses workers.

In Java 21, virtual threads also inherit `InheritableThreadLocal` by default upon creation. Consequently, switching to virtual threads does not automatically eliminate context inheritance. You must explicitly decide which context is allowed to pass to new threads, whether that value is immutable, and who is responsible for cleanup.

## 1. ThreadLocal and InheritableThreadLocal

`ThreadLocal<T>` stores a separate value for each thread. A newly created child thread does not automatically receive its parent thread's `ThreadLocal` values.

`InheritableThreadLocal<T>` is a subclass of `ThreadLocal<T>`. When a new thread is created, Java can initialize the corresponding entry in the child thread from the parent thread's value.

```java
private static final ThreadLocal<String> LOCAL = new ThreadLocal<>();
private static final InheritableThreadLocal<String> INHERITED =
        new InheritableThreadLocal<>();

static void compareInheritance() throws InterruptedException {
    LOCAL.set("local-value");
    INHERITED.set("inherited-value");

    Thread child = Thread.ofPlatform().start(() -> {
        System.out.println(LOCAL.get());     // null
        System.out.println(INHERITED.get()); // inherited-value
    });

    child.join();
    LOCAL.remove();
    INHERITED.remove();
}
```

The child thread receives the `INHERITED` value when created. Regular `ThreadLocal` does not propagate the parent thread's value to the child thread.

## 2. Values Are Inherited at Thread Creation Time

Inheritance occurs when the child thread is created, not each time the child thread starts a task. `InheritableThreadLocal.childValue(parentValue)` is called on the parent thread to determine the child thread's initial value.

By default, `childValue()` returns `parentValue` itself. This means the value is inherited by reference, not by automatically copying the object.

```java
private static final InheritableThreadLocal<String> REQUEST_ID =
        new InheritableThreadLocal<>();

static void showCreationTimeInheritance() throws InterruptedException {
    REQUEST_ID.set("request-A");

    Thread child = Thread.ofVirtual().start(() ->
            System.out.println(REQUEST_ID.get()));

    REQUEST_ID.set("request-B");
    child.join();

    REQUEST_ID.remove();
}
```

The child thread was created when the parent's value was `request-A`, so its initial value is `request-A`. Changing the parent thread's value to `request-B` afterward does not update the child thread's own entry.

For mutable objects, both threads can end up holding a reference to the same object. When one side mutates that object, the other side can observe the change.

## 3. Shallow Copy Risk: Two Threads Sharing One Mutable Object

The following example uses a `Map` as a request context. Because the default `childValue()` returns the same reference, modifying the map's contents in the child thread also mutates the map held by the parent thread:

```java
import java.util.HashMap;
import java.util.Map;

private static final InheritableThreadLocal<Map<String, String>> CONTEXT =
        new InheritableThreadLocal<>();

static void demonstrateSharedReference() throws InterruptedException {
    Map<String, String> parentContext = new HashMap<>();
    parentContext.put("requestId", "req-42");
    CONTEXT.set(parentContext);

    Thread child = Thread.ofVirtual().start(() -> {
        CONTEXT.get().put("worker", "catalog");
    });

    child.join();
    System.out.println(CONTEXT.get());
    // {requestId=req-42, worker=catalog}

    CONTEXT.remove();
}
```

This is object sharing, not an independent copy. If multiple threads read and write the map concurrently, the application must also ensure thread safety for the map itself. `InheritableThreadLocal` does not automatically add locks or guarantee thread-safety for the stored object.

The same risk appears with `Map`, `List`, mutable DTOs, objects holding a session, or a context with nested fields. Even when copying the outer container, inner mutable objects can still share references.

## 4. Customizing childValue to Create a Copy

You can override `childValue()` to produce a separate value for the child thread:

```java
import java.util.HashMap;
import java.util.Map;

private static final InheritableThreadLocal<Map<String, String>> CONTEXT =
        new InheritableThreadLocal<>() {
            @Override
            protected Map<String, String> childValue(
                    Map<String, String> parentValue) {
                return parentValue == null
                        ? null
                        : new HashMap<>(parentValue);
            }
        };
```

`new HashMap<>(parentValue)` creates a new map for the child thread. Structural changes to the map in the child thread do not alter the parent thread's map.

This is only a shallow copy. If the map's values are mutable objects, those values are still shared. When deeper isolation is needed, create a copy suited to the data model or use an immutable context object. Avoid writing generic deep-copy logic without fully understanding object lifecycles and relationships.

## 5. Thread Pool Risk: Context Binds to the Worker, Not Each Task

A thread pool reuses worker threads across many tasks. When an executor creates a worker, the worker inherits `InheritableThreadLocal` from whichever thread triggers worker creation. That value stays bound to the worker; it is not automatically replaced with the context of each thread that submits subsequent tasks.

Example scenario:

1. Request A submits the first task and causes the executor to create worker W1.
2. W1 is created while Request A's handling thread has `InheritableThreadLocal` containing `request-A`.
3. After task A completes, the executor keeps W1 for reuse.
4. Request B submits a task to W1; if the context was not cleared or replaced, task B can see `request-A`.

Thus, `InheritableThreadLocal` is not a reliable per-task context-propagation mechanism in an executor that reuses workers. Inheritance happens only when the worker is created, whereas submitting a task does not create a new child thread.

When tasks run on a virtual-thread-per-task executor, each task typically gets a new virtual thread. That virtual thread inherits context from the submitting thread at creation time by default. While this can be useful, it can also unintentionally pass sensitive information or unnecessary context into new tasks.

## 6. Disabling Inheritance When Creating Threads

Java 21 lets you disable `InheritableThreadLocal` inheritance via `Thread.Builder.inheritInheritableThreadLocals(false)`. This works with either virtual threads or platform threads:

```java
Thread worker = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .name("isolated-worker")
        .start(() -> {
            // Does not receive InheritableThreadLocal values from the creating thread.
            processJob();
        });

worker.join();
```

To create an executor that runs each task on a virtual thread without inheriting context:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .factory();

try (ExecutorService executor = Executors.newThreadPerTaskExecutor(factory)) {
    executor.submit(() -> processJob());
}
```

When inheritance is disabled, tasks do not automatically receive values from the submitting thread. If a task needs part of the context, pass the required data explicitly via parameters or a task wrapper.

The convenience method `Thread.startVirtualThread(task)` uses default settings and provides no option to disable inheritance. When you need control over inheritance, use the `Thread.ofVirtual()` builder.

## 7. Passing Context Explicitly per Task

With executors that reuse workers, a controllable approach is to capture the needed context at task submission, install it while the task runs, and clean it up in `finally`.

```java
record RequestContext(String requestId, String tenantId) {}

private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

static Runnable withContext(Runnable task, RequestContext snapshot) {
    return () -> {
        CURRENT.set(snapshot);
        try {
            task.run();
        } finally {
            CURRENT.remove();
        }
    };
}

// At the task submission site:
RequestContext snapshot = new RequestContext("req-42", "tenant-a");
executor.submit(withContext(() -> processJob(), snapshot));
```

This wrapper makes clear which context is passed to the task and guarantees the worker's context is cleaned up after the task finishes, even if the task throws an exception. In systems with nested contexts, the wrapper should save and restore the previous value rather than always removing; pick a policy consistent with how executors and frameworks manage tasks.

The context record in the example is only shallowly immutable. Use immutable components such as `String`, primitives, or immutable value objects; if a record holds a `Map` or mutable object, copy or protect it separately.

## 8. Cleaning Up Context and Avoiding Data Leaks

`remove()` deletes the entry only on the calling thread. Calling `CONTEXT.remove()` on the parent thread does not delete the entry inherited by a child thread. Each thread must clean up its own value when its work lifecycle ends.

With reused workers, set and remove context around each task in `try/finally`. Otherwise, data from an earlier task can persist and be mistakenly read by a subsequent task.

Do not automatically propagate sensitive values such as access tokens, credentials, session objects, or user permissions to every child thread. Pass only the fields genuinely required by the task and consider the thread's lifetime relative to the request that created it.

## 9. When Should You Use InheritableThreadLocal?

| Situation | Recommendation |
|---|---|
| Child thread is created directly and needs a small, immutable context | `InheritableThreadLocal` can be suitable |
| Context contains mutable objects | Use `childValue()` to copy appropriately or pass an immutable context |
| Tasks run on an executor that reuses workers | Pass context per task via a wrapper/task decorator; do not rely on worker-creation inheritance |
| Tasks run on virtual thread-per-task | Decide explicitly whether inheritance is needed; disable via builder if not |
| Context contains sensitive data or access permissions | Pass minimal required data and control lifecycle/cleanup |
| Child threads do not need context | Disable inheritance via `inheritInheritableThreadLocals(false)` |

Do not use `InheritableThreadLocal` as a global state store or an automatic cross-thread data synchronization mechanism. It only determines the initial value for a new thread; it does not manage request lifecycles, propagate context per task, or make objects thread-safe.

## 10. Java 21 APIs to Remember

| API | Role |
|---|---|
| `InheritableThreadLocal<T>` | Stores a value that can be inherited when creating child threads |
| `childValue(T parentValue)` | Determines the child thread's initial value; defaults to returning the same reference |
| `ThreadLocal.remove()` | Removes the current thread's entry |
| `Thread.ofVirtual()` | Creates a virtual thread builder |
| `Thread.ofPlatform()` | Creates a platform thread builder |
| `Thread.Builder.inheritInheritableThreadLocals(false)` | Disables inheritable thread-local inheritance on thread creation |
| `Thread.Builder.factory()` | Creates a `ThreadFactory` with the builder's configuration |
| `Executors.newThreadPerTaskExecutor(ThreadFactory)` | Creates an executor that starts one thread per task using the configured factory |

## 11. Compiling with Java 21

`InheritableThreadLocal`, `Thread.Builder`, and the executor APIs in this lesson can all be used with Java 21 without enabling Preview.

```bash
javac --release 21 -d out src/InheritableContextDemo.java
java -cp out InheritableContextDemo
```

Set the compiler release or toolchain to 21 to verify syntax and APIs against the target version. Do not add `--enable-preview` for the examples in this lesson.

## 12. References

- [Java SE 21 API — InheritableThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [Java SE 21 API — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE 21 API — Thread.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html)
- [Java SE 21 API — Thread.Builder.OfVirtual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
