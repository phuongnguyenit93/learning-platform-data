# Registering Cleanup State That Does Not Reference the Object with `Cleaner`

`java.lang.ref.Cleaner` was introduced in Java 9 to register a cleaning action to be performed when the registered object becomes *phantom reachable*. This API is useful when an object represents an off-heap resource, such as a native handle, a file descriptor managed by a native library, or a memory region outside the JVM.

The most important condition is that **the cleaning action and all state it holds must not reference back to the registered object**. If the action retains that object directly or indirectly, the object cannot become phantom reachable and Cleaner will not be able to trigger cleanup automatically.

In modern applications, release resources explicitly using `AutoCloseable` and `try-with-resources`. `Cleaner` serves as a fallback when the caller forgets to close the object; do not use it as the primary resource lifecycle management mechanism.

## 1. How Does Cleaner Manage the Cleanup Lifecycle?

`Cleaner` manages registered objects along with their corresponding cleaning actions. When a registered object becomes phantom reachable, Cleaner can run the action on its cleanup thread.

General lifecycle:

1. Create or use a shared Cleaner.
2. Create cleanup state independent of the object that owns the resource.
3. Call `cleaner.register(referent, action)` and retain the `Cleaner.Cleanable`.
4. When explicit release is needed, call `cleanable.clean()`.
5. If the caller does not call `clean()`, Cleaner may run the action after the referent becomes phantom reachable.
6. The action is executed at most once for that registration; subsequent calls to `clean()` do not release the resource again.

```text
Resource object
     |
     | register(this, cleanupState)
     v
Cleaner.Cleanable -----> cleanupState
     |                       |
     | clean()               | holds only resource handle
     | or referent           | and independent data
     | phantom reachable     v
     +-----------------> release resource
```

By default, `Cleaner` uses a daemon thread to process automatic actions. Because this thread does not keep the JVM alive, applications must not rely on Cleaner to guarantee that resources are definitely released before the process terminates.

## 2. Why Must the Cleaning Action Not Retain the Referent?

When calling:

```java
Cleaner.Cleanable cleanable = cleaner.register(resource, action);
```

Cleaner must wait until `resource` has no strong, weak, or soft references remaining and becomes phantom reachable. If the cleaning action holds a strong reference to `resource` itself, the reference chain looks like:

```text
Cleaner
   |
   v
cleanup action
   |
   v
resource (referent)
```

Cleaner still holds the action so it can run it, and the action in turn holds the resource, so the resource can never become phantom reachable. The cleaning action will never be triggered automatically.

### Ways the Referent Is Accidentally Retained

- A lambda using `this`, such as `() -> release(this.handle)`, because the lambda captures the current object.
- A method reference such as `this::release`, because the method reference retains the receiver.
- A non-static inner class, because an instance of an inner class holds an implicit reference to the outer instance.
- A state object with an `owner` or `resource` field, or a closed-over callback referencing the object to be cleaned.
- A collection or listener held by the cleaning action that contains a back-reference to the referent.

The simple solution is to use a **static nested class** as the cleanup state. A static nested class has no implicit reference to the outer instance. Put into the state only the independent data needed to release the resource, such as a native handle, file descriptor, or memory address.

## 3. Separating Cleanup State from the Resource-Owning Object

A common design has three components:

- `Resource`: the object the application uses and registers with Cleaner.
- `CleanupState`: independent state, implementing `Runnable`, holding only the data necessary to release the resource.
- `Cleaner.Cleanable`: the registration handle used to request explicit cleanup.

Structural example:

```java
private static final Cleaner CLEANER = Cleaner.create();

private static final class CleanupState implements Runnable {
    private final AtomicLong resourceId;

    CleanupState(long resourceId) {
        this.resourceId = new AtomicLong(resourceId);
    }

    @Override
    public void run() {
        long id = resourceId.getAndSet(0);
        if (id != 0) {
            releaseResource(id);
        }
    }
}
```

`CleanupState` is static and holds only an independent resource ID. It has no field pointing to `Resource`, does not receive `Resource` in its constructor, and does not call instance methods of `Resource`.

`AtomicLong.getAndSet(0)` retrieves the handle and transitions the state to the closed value in a single atomic operation. If both `close()` and Cleaner attempt to run the action, only one side retrieves a non-`0` handle; the resource is therefore released only once. The example uses `0` as a sentinel, so in a real application choose a sentinel appropriate for the handle type; if `0` is a valid value, use a separate status flag.

## 4. Registering with `Cleaner.register`

Registration method:

```java
Cleaner.Cleanable register(Object obj, Runnable action);
```

`obj` is the referent to track; `action` is the action executed when cleanup occurs. The method returns a `Cleanable` so the caller can proactively clean up.

Example:

```java
CleanupState state = new CleanupState(nativeHandle);
Cleaner.Cleanable cleanable = CLEANER.register(this, state);
```

Keep the `Cleanable` in the resource-owning object so `close()` can call `cleanable.clean()`. Cleaner retains the registration and the necessary cleanup state, but the cleanup state must remain independent of the referent.

Do not create a new Cleaner for each resource. `Cleaner.create()` creates its own manager and daemon thread; typically use a shared static Cleaner for the class or for a group of resources sharing the same policy.

## 5. `Cleanable.clean()` and Idempotent Cleanup

`Cleaner.Cleanable` provides the method:

```java
void clean();
```

Calling `clean()` requests execution of the cleaning action and removes the registration. The action is executed at most once, even when:

- The caller calls `close()` multiple times.
- Cleaner has already started automatic cleanup.
- The caller calls `clean()` after cleanup has completed.

Therefore, `close()` should be idempotent: calling it once or multiple times does not release the resource twice and does not transition the object into an invalid state outside the defined contract.

The cleanup state should still protect itself with an atomic flag or appropriate synchronization mechanism. This is especially important when the cleaning action can race with explicit closing or with resource usage operations.

## 6. Complete Example: Resource Using Cleaner Without Retaining the Referent

The following program simulates a native resource using an ID. `CleanupState` is a static nested class holding only the ID and `AtomicLong`; it does not reference the `Resource` object. `Resource.close()` calls `Cleanable.clean()` to release immediately and safely when called multiple times.

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

public class Main {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class CleanupState implements Runnable {
        private final AtomicLong resourceId;

        CleanupState(long resourceId) {
            this.resourceId = new AtomicLong(resourceId);
        }

        @Override
        public void run() {
            long id = resourceId.getAndSet(0);
            if (id != 0) {
                releaseResource(id);
            }
        }
    }

    private static final class Resource implements AutoCloseable {
        private final CleanupState state;
        private final Cleaner.Cleanable cleanable;

        Resource(long resourceId) {
            state = new CleanupState(resourceId);
            cleanable = CLEANER.register(this, state);
        }

        long id() {
            long id = state.resourceId.get();
            if (id == 0) {
                throw new IllegalStateException("resource is closed");
            }
            return id;
        }

        boolean isClosed() {
            return state.resourceId.get() == 0;
        }

        @Override
        public void close() {
            cleanable.clean();
        }
    }

    private static void releaseResource(long resourceId) {
        System.out.println("released resource: " + resourceId);
    }

    public static void main(String[] args) {
        Resource resource = new Resource(73);
        System.out.println("resource id: " + resource.id());
        resource.close();
        resource.close();
        System.out.println("closed: " + resource.isClosed());
    }
}
```

Save as `Main.java`, compile, and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
resource id: 73
released resource: 73
closed: true
```

The action merely prints a message to simulate releasing a native resource. In a real application, replace `releaseResource` with the appropriate resource release call; the cleanup state still holds only the handle or independent data, without retaining `Resource`.

## 7. Combining with `AutoCloseable` and try-with-resources

`Cleaner` does not replace explicit resource closing. When a resource has a clear lifecycle, implement `AutoCloseable` and use `try-with-resources`:

```java
try (Resource resource = new Resource(73)) {
    System.out.println("using resource: " + resource.id());
}
```

Upon exiting the `try` block, Java automatically calls `close()`. In the design above, `close()` calls `cleanable.clean()`, so cleanup happens immediately at close time. If the caller forgets to close and the object later becomes phantom reachable, Cleaner serves as a fallback layer.

This combination provides two cleanup paths:

- **Primary path:** `close()` or `try-with-resources` releases the resource deterministically.
- **Fallback path:** Cleaner handles the case where the object is forgotten and eventually becomes phantom reachable.

Do not call `System.gc()` to try to force cleanup in application logic. Requesting GC is only a hint and does not guarantee that objects are collected or that the cleaning action runs at a specific time.

## 8. Thread Executing the Cleaning Action

The cleaning action can be triggered by the Cleaner thread when the referent becomes phantom reachable, or by the thread calling `Cleanable.clean()` when the caller proactively cleans up.

Therefore, the cleaning action should be designed to run safely in multiple contexts:

- Do not assume it runs on the UI thread, request thread, or the thread that created the resource.
- Do not access mutable state of the referent.
- Do not depend on cleanup ordering among different resources.
- Avoid long blocking, indefinite waiting, or prolonged I/O; a slow action can delay other cleanups on the Cleaner thread.
- Do not let exceptions escape from the action as an error-reporting mechanism to the caller; automatic cleanup is not a business error-handling channel.
- Ensure the release operation is safe when invoked after an explicit close.

If closing the resource can fail and the caller needs to handle the error, perform that operation in `close()` according to the `AutoCloseable` contract. Cleaner is only a fallback; do not rely on it to return errors to the site that created the resource.

## 9. Cleanup State and Synchronization When the Resource Is Used Concurrently

The example above ensures the handle is retrieved and released at most once, but a real-world resource may be used across multiple threads. In that case, resource usage operations and close operations need clear synchronization rules.

Example of a race to handle:

1. Thread A reads the handle to start a native operation.
2. Thread B calls `close()` and releases the handle.
3. Thread A continues using the already-released handle.

`AtomicLong.getAndSet(0)` prevents repeated release, but by itself it does not ensure an in-progress operation will not have its resource released midway. Depending on the native API, locks, reference counting, leases, or a retain/release mechanism are needed to ensure the resource stays alive for the duration of the operation.

Do not hold the referent object's lock inside the cleaning action if the action can run after the object is no longer normally accessible. Place necessary synchronization data in the independent cleanup state and design lock ordering to avoid deadlock.

## 10. Creating a Cleaner with a Custom ThreadFactory

`Cleaner.create()` uses the default configuration. The API also allows passing a `ThreadFactory` when control over how the cleanup-processing thread is created is needed:

```java
ThreadFactory factory = task -> {
    Thread thread = new Thread(task, "resource-cleaner");
    thread.setDaemon(true);
    return thread;
};

Cleaner cleaner = Cleaner.create(factory);
```

The cleanup thread should be a daemon so it does not keep the JVM alive solely because registrations still exist. The custom thread factory should create appropriately configured threads; do not use the Cleaner thread for regular application work.

## 11. Testing Cleaner Properly

Do not write tests that depend on GC timing. Instead, test deterministic behavior via `Cleanable.clean()`:

1. Create the resource and verify the handle is usable.
2. Call `close()` and verify the cleanup state has transitioned to closed.
3. Call `close()` again and verify release happens only once.
4. Call `id()` after closing and verify the API rejects using a closed resource.
5. Verify the cleanup state has no fields or callbacks retaining the referent.
6. Verify try-with-resources invokes cleanup when exiting scope.
7. For multithreaded resources, test races between use and close using the resource's actual synchronization mechanism.

Do not use `Thread.sleep()` or `System.gc()` as proof that Cleaner ran. GC can be delayed depending on memory pressure, collector, and runtime state.

## 12. Common Pitfalls

1. **Cleaning action captures `this`.** The action keeps the registered object alive so the object cannot become phantom reachable.
2. **Using a non-static inner class as cleanup state.** An instance inner class holds an implicit reference to the outer object.
3. **Calling instance methods of Resource from the action.** This usually forces the action to retain the referent; move release logic to a static method taking an independent handle.
4. **Creating a Cleaner for every object.** This creates many unnecessary managers and daemon threads; use a shared Cleaner.
5. **Relying solely on Cleaner to close files or sockets.** GC timing is non-deterministic; use `AutoCloseable` and try-with-resources for the primary path.
6. **Not keeping `Cleanable`.** Without retaining the registration handle, the owning object cannot proactively trigger cleanup via `close()`.
7. **Non-idempotent cleanup.** Explicit close and automatic cleanup can race; use atomic state to release only once.
8. **Long-blocking cleaning action.** A slow action can delay other actions; perform only the necessary release work.
9. **Assuming the Cleaner thread keeps the JVM alive.** Cleaner threads are daemons by default; the process can exit before fallback cleanup runs.
10. **Using `System.gc()` to control lifecycle.** GC does not guarantee execution timing; do not use it in place of explicit close.
11. **Assuming atomic close protects all concurrent operations.** Resource usage duration must also be synchronized, not just the release operation.
12. **Letting cleanup state retain the object indirectly.** Inspect collections, callbacks, listeners, and nested objects as well, not just direct fields.

## 13. Key Takeaways

1. `Cleaner` was introduced in Java 9 and runs a cleaning action when the referent becomes phantom reachable.
2. The cleaning action and all state it holds must not directly or indirectly reference the referent.
3. Use a static nested cleanup state containing only the native handle or independent data needed for release.
4. `Cleaner.register(referent, action)` returns a `Cleaner.Cleanable`; retain it to support explicit cleanup.
5. `Cleanable.clean()` enables immediate closing, and the action is executed at most once.
6. Implement `AutoCloseable`; prefer `close()` and try-with-resources, using Cleaner as a fallback.
7. The cleaning action can run on the Cleaner daemon thread or the thread calling `clean()`; do not assume a specific thread.
8. Use atomic state to prevent repeated release, while also designing separate synchronization for resource usage operations.
9. Do not rely on `System.gc()` or Cleaner to guarantee resource release timing.
