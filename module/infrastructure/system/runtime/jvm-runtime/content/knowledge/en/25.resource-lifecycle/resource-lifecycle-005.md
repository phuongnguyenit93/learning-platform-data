# Finalization and the Deprecation-for-Removal Roadmap Across JDK Versions

## Lesson Objectives

After this lesson, you will be able to:

- Explain what finalization is and why `Object.finalize()` is not a reliable resource management mechanism.
- Describe the lifecycle of an object with a finalizer: becoming unreachable, entering finalization, possible resurrection, and eventual reclamation.
- Recognize risks around execution timing, performance, deadlock, security, resurrection, and errors in finalizers.
- Distinguish the JDK 9 deprecation milestone from the JDK 18 deprecation-for-removal milestone.
- Accurately read the support status in JDK 27: `Object.finalize()` still exists but is deprecated for removal; certain specific finalizers have been removed.
- Use `--finalization=disabled` to test whether an application still depends on finalization.
- Migrate from finalizers to `AutoCloseable`/`try-with-resources`, `Cleaner`, or `PhantomReference` according to the resource type.
- Plan an audit and migration across JDK versions, including checking source code, dependencies, tests, and behavior with finalization disabled.

## 1. What Was Finalization Created For?

Java objects are normally reclaimed when no longer reachable from GC roots. For objects managing off-heap resources such as file descriptors, sockets, native handles, or native memory regions, there is a problem: reclaiming Java memory does not automatically close operating system resources.

Finalization was historically provided as a fallback mechanism. A class could override `Object.finalize()` so the JVM would invoke this method after the object was no longer referenced by the application and before the object's memory was reclaimed.

Legacy-style example:

```java
class LegacyFile {
    private final int fileDescriptor;

    LegacyFile(int fileDescriptor) {
        this.fileDescriptor = fileDescriptor;
    }

    @Override
    protected void finalize() throws Throwable {
        closeNative(fileDescriptor);
        super.finalize();
    }
}
```

This example illustrates a historical pattern, not how new code should be written. If an application relies on a finalizer to close files, sockets, or native handles, resource release timing depends on GC and finalization machinery. That can exhaust file descriptors or native resources before the finalizer runs.

Finalization is not a destructor invoked right when a variable leaves scope. Java provides no specific timing guarantee that a finalizer will run after an object becomes unreachable.

## 2. Lifecycle of an Object with a Finalizer

### 2.1. From Reachable to Finalization

An object can become unreachable when no strong reference paths from GC roots remain. If the object's class has a finalizer requiring execution and finalization is enabled, the JVM may route the object through finalization processing.

Conceptually:

```mermaid
flowchart TD
    A[Object is reachable] --> B[No reference paths from GC roots]
    B --> C[Object is considered for finalization]
    C --> D[Finalizer may be queued and run later]
    D --> E{Does finalizer resurrect object?}
    E -->|Yes| F[Object becomes reachable again]
    F --> G[Next unreachability does not call finalizer again]
    G --> H[Object may be reclaimed when no longer needing finalization]
    E -->|No| H
```

This is a conceptual model. GC and finalization can occur asynchronously; timing between steps is not guaranteed.

### 2.2. Finalizers Are Not Called Right When an Object Becomes Unreachable

GC may detect that an object is unreachable, yet running its finalizer can be delayed. Finalizers run on a finalization service thread, not as an immediate `close()` call at the point the object loses its reference.

If a finalizer runs slowly or blocks, other objects waiting for finalization can be retained longer. Object memory and associated resources may therefore persist longer than expected.

### 2.3. A Finalizer Is Called At Most Once

For a given object, the JVM never calls its finalizer a second time after the finalizer has already executed. If the finalizer makes the object reachable again, the object can keep living. When the object becomes unreachable again, the finalizer is not called again; the object can be reclaimed without a second finalization cleanup pass.

This is a major reason finalizers cannot replace a lifecycle API with explicit state.

### 2.4. Resurrection

A finalizer can republish `this` into a static field or another reachable structure:

```java
final class LegacyResurrection {
    static volatile LegacyResurrection rescued;

    @Override
    protected void finalize() {
        rescued = this;
    }
}
```

An object previously considered unreachable can become reachable again. This is called resurrection. It complicates reasoning about lifecycles, can leave an object partially cleaned up yet still in use, and can introduce security issues if the object was incompletely initialized or invariants were broken.

Do not use resurrection as a resource-recovery technique. Design explicit ownership and open/closed states.

### 2.5. Exceptions in Finalizers

Uncaught exceptions in a finalizer are not propagated back to the thread that made the object unreachable or to the original caller. The JVM ignores the exception per the finalization contract. Consequently, resource-closing failures inside finalizers are very hard to observe and handle reliably.

If an explicit `close()` fails, the application can log, retry per policy, or propagate an error to the caller. Finalizers provide no equivalent error channel.

## 3. Why Does Finalization Cause Problems?

### 3.1. No Timing Guarantees

GC may not run immediately when an object becomes unreachable. Even when GC runs, the finalizer might not execute right away. `System.gc()` is only a best-effort GC request and does not guarantee a specific object's finalizer will run at a desired time.

Finite resources such as file descriptors, sockets, native handles, or off-JVM locks must be released under a deterministic lifecycle. Waiting for GC can exhaust resources even while the heap has ample room.

### 3.2. Finalizer Threads Can Block

A slow finalizer, or one waiting on I/O, waiting on a lock, or deadlocked, can back up the finalization queue. Many unreachable objects then remain unfreed on the heap while native resources remain held.

Never perform network I/O, unbounded waits, or call potentially blocking code inside a finalizer. Even when a finalizer is short, the mechanism still offers no guaranteed execution timing.

### 3.3. Increased GC Cost and Longer Object Retention

Objects with finalizers require special lifecycle handling. They can survive longer than a typical GC cycle, increasing retained heap and creating extra runtime work. Workloads allocating many objects with finalizers can increase allocation and GC overhead.

### 3.4. Finalizers Can Run on Objects in Unexpected States

`finalize()` is an overridable method and can run when the object is no longer held by the application. Code inside can call other methods, access subclass state, or republish the object. If a constructor fails partway after the object has been allocated, a subclass finalizer may still be considered in the lifecycle; cleanup code must deal with incompletely initialized state.

This expands the bug surface and security risk. A poorly designed finalizer can expose objects or resources in invalid states.

### 3.5. No Ordering Between Finalizers of Different Objects

If two objects with finalizers reference each other or have cleanup order dependencies, the application cannot assume which finalizer runs first. Finalization provides no reliable cleanup dependency graph.

### 3.6. Finalizers Can Be Disabled or Removed

Since JDK 18, finalization has been deprecated for removal. The JVM provides a testing option to disable finalization. An application still depending on finalizers may change behavior when run with this option or on a future JDK that removes the mechanism.

## 4. Roadmap Across JDK Versions

It is important to distinguish when an API was deprecated from when the mechanism was deprecated for removal. The milestones below reflect current OpenJDK/Oracle JDK documentation; other distributions may have separate update schedules or notes.

| Version | Change | Migration Significance |
|---|---|---|
| JDK 1.0 onward | Finalization is present in the Java platform | Legacy code may override `Object.finalize()` |
| JDK 9 | `Object.finalize()` is deprecated | Deprecation warnings appear; cleanup should move to explicit lifecycle APIs |
| JDK 18 | JEP 421 deprecates finalization for removal; related finalization APIs are marked accordingly | Must plan to eliminate dependencies; can test with `--finalization=disabled` |
| JDK 26 | `Object.finalize()` still exists and is deprecated for removal; JDK docs still describe finalization as enabled by default | Do not misinterpret "deprecated for removal" as already deleted |
| JDK 27 | `Object.finalize()` remains in the API and continues to be deprecated for removal; finalization remains enabled by default. Specifically, `ThreadPoolExecutor.finalize()` has been removed | Check both the general API and specific finalizers removed from individual classes |
| Future JDK | Documentation describes a roadmap to disable by default and later remove the mechanism | Do not guess a specific release number without an official announcement |

### 4.1. JDK 9: Deprecated

JDK 9 marked `Object.finalize()` as deprecated. The goal was to warn that finalization causes performance, deadlock, and hang issues, while guiding users toward `Cleaner` or `PhantomReference` for fallback cleanup and `AutoCloseable` for explicit cleanup.

Deprecated does not mean the API disappeared. Code still compiles and runs, but should be audited.

### 4.2. JDK 18: Deprecated for Removal and Disable Option

JEP 421 placed finalization into deprecated-for-removal status. Related APIs such as `Runtime.runFinalization()`, `System.runFinalization()`, and several JDK finalizers were also marked.

JDK 18 added the option:

```bash
java --finalization=disabled -jar application.jar
```

This option disables the JVM's invocation of finalizers. It was introduced to test early whether an application still relies on finalization. Disabling finalization does not automatically replace missing cleanup actions; if an application still relies on finalizers, resources may not be released.

### 4.3. JDK 26 and JDK 27: The General API Still Exists

In Java SE 26 and Java SE 27 documentation, `Object.finalize()` is still listed as deprecated and subject to removal. JDK 26 documentation states finalization remains enabled by default; the command-line option can disable it for testing.

JDK 27 specifically removes `ThreadPoolExecutor.finalize()`. This is a class-specific change; it does not mean `Object.finalize()` or the entire finalization mechanism has been removed from JDK 27.

### 4.4. Do Not Tie a Roadmap to an Unannounced Removal Date

JEP 421 outlines the direction: first disable finalization by default in a future release, then remove it in a subsequent release. When release documentation has not specified exact versions, migration planning should rely on running cleanly with finalization disabled and supported APIs rather than guessing a removal date.

## 5. Testing Applications with Finalization Disabled

### 5.1. Running a Dedicated Test Profile

On JDKs supporting the option, run the application or test suite with:

```bash
java --finalization=disabled -jar application.jar
```

For build tools, pass the option to the JVM running the tests, not merely the compiler. For example, with a separately configured test JVM, verify that the actual test process receives `--finalization=disabled`.

### 5.2. Flows to Test

- Opening and closing files, sockets, database connections, and native handles.
- Successful constructors and constructors failing mid-execution.
- Exceptions occurring while processing a resource.
- Timeouts, cancellation, and shutdown hooks.
- Resources passed across multiple methods or multiple wrapper layers.
- Resources held in caches, collections, or callbacks.
- Repeated closes and calling methods after closing.
- Native memory / direct buffers released according to lifecycle.

### 5.3. What Can Happen When Finalization Is Disabled?

If code closes resources only in `finalize()`, resources may stop closing when running with finalization disabled. Symptoms can include:

- File descriptors or sockets steadily increasing.
- Native handles not being released.
- Native memory or buffer pools growing.
- Tests relying on GC to finish cleanup hanging or failing.
- Tests passing with finalization enabled but failing when disabled.

Do not work around this by calling `System.gc()` or `System.runFinalization()` frequently. Move ownership to explicit cleanup.

## 6. Preferred Alternative: `AutoCloseable` and try-with-resources

### 6.1. Explicit Scope-Based Cleanup

When the caller knows when a resource is no longer needed, provide `close()` and implement `AutoCloseable`:

```java
final class NativeFile implements AutoCloseable {
    private long handle;

    NativeFile(long handle) {
        this.handle = handle;
    }

    @Override
    public void close() {
        long current = handle;
        if (current != 0) {
            handle = 0;
            NativeApi.close(current);
        }
    }
}
```

This example assumes `NativeApi.close()` throws no checked exceptions and the object is used from a single thread or synchronized appropriately. In production, ensure thread safety if `close()` can run concurrently with other operations; closed state should be updated atomically when needed.

### 6.2. Using try-with-resources

```java
try (NativeFile file = NativeFile.open(path)) {
    file.process();
}
```

On exiting the block, `close()` is called automatically, even if the body throws an exception. If multiple resources are declared, they are closed in the reverse order of opening.

If the body throws an exception and `close()` also throws an exception, the exception from `close()` is normally recorded as a suppressed exception on the primary exception. This preserves the original error while still surfacing the cleanup failure.

### 6.3. Designing a Good `close()`

- Should be idempotent: calling it multiple times does not free the same handle twice.
- Transitions the resource consistently to a closed state.
- Releases the resource as soon as possible without waiting for GC.
- If closing fails, clearly defines whether the resource has been relinquished or can be retried.
- Never lets cleanup exceptions mask the primary error the caller needs to handle.
- After closing, methods using the resource should report state clearly, typically via `IllegalStateException` or a specific contract.

### 6.4. Clear Ownership

A class should specify who owns the resource and who has the right to close it. If a method only borrows a resource, it should not close the caller's resource itself. If a wrapper owns a resource, the wrapper's `close()` must close the underlying resource in the proper order.

This is a fundamental difference from finalization: cleanup no longer depends on GC guessing which object is responsible for releasing the resource.

## 7. `Cleaner`: Fallback When an Object Becomes Phantom Reachable

### 7.1. Role of Cleaner

`java.lang.ref.Cleaner` provides a mechanism to register a cleaning action to execute after the registered object becomes phantom reachable. `Cleaner` uses `PhantomReference` and `ReferenceQueue` internally.

`Cleaner` is suitable as a **safety net** for native resources in case callers forget to call `close()`. Explicit cleanup remains the primary path; `Cleaner` offers no timing guarantees and should not be the sole mechanism for closing bounded resources.

### 7.2. Example of Cleaner Without Retaining the Object to Clean

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

final class NativeBuffer implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    // State must be separate from NativeBuffer and must not reference back to it.
    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                NativeApi.free(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeBuffer(long handle) {
        this.state = new State(handle);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }
}
```

This is an abbreviated example. `State` is a static nested class holding only the native handle; it does not retain `NativeBuffer` or an inner-class reference pointing to the owner. `AtomicLong.getAndSet(0)` ensures cleanup retrieves the handle only once if `close()` and `Cleaner` race.

### 7.3. Important Rules When Using Cleaner

- The cleaning action must not hold a strong reference to the registered object. If it does, the object never becomes phantom reachable and automatic cleanup never runs.
- Avoid lambdas or inner classes that accidentally capture `this`.
- Cleaning actions should be short, non-blocking, and never wait indefinitely for resources; a blocked action can delay other actions on the same `Cleaner`.
- Use separate state to clean up native resources; do not read fields of an object that has already become unreachable.
- Ensure cleanup runs only once and handle races between explicit `close()` and automatic cleanup.
- Do not rely on `Cleaner` during process shutdown or `System.exit`; there is no guarantee all cleaning actions will complete.
- Exceptions from cleaning actions are not a reliable error-reporting channel to callers.

### 7.4. Cleaner Does Not Replace try-with-resources

When the caller knows a resource is no longer needed at the end of a block, it must call `close()` immediately. `Cleaner` only handles cases where callers forget or objects are abandoned. For files, sockets, transactions, or database connections, waiting for phantom reachability can exhaust pools or resources before cleanup runs.

## 8. `PhantomReference` and `ReferenceQueue`

### 8.1. When Is the Low-Level API Needed?

`PhantomReference` allows a reference-queue management system to receive notifications when a referent has become phantom reachable. Unlike weak references, `PhantomReference.get()` always returns `null`; code cannot recover the object to call cleanup methods on it.

Instead, the application keeps independent cleanup state in a phantom-reference wrapper. When the reference is enqueued, a worker reads the state and releases the native resource.

### 8.2. Conceptual Model

```mermaid
flowchart TD
    A[Object and native handle state] --> B[PhantomReference registered]
    B --> C[Object becomes phantom reachable]
    C --> D[ReferenceQueue receives reference]
    D --> E[Cleanup worker reads independent state]
    E --> F[Release native resource]
    F --> G[Remove reference from registry]
```

The worker must keep the phantom reference in a strong registry until it is enqueued; if the reference wrapper is GC'd first, the application loses the ability to receive the notification. Cleanup state must not retain the referent.

### 8.3. Cleaner Is Usually the Simpler Choice

`Cleaner` encapsulates managing phantom references, queues, and cleanup threads. Use `PhantomReference` directly only when you need custom queue control, scheduling, batching, or specialized lifecycles that `Cleaner` does not satisfy.

Regardless of which API is used, automatic cleanup remains a non-deterministic fallback. Resources requiring immediate closing should use `AutoCloseable`.

## 9. `Reference.reachabilityFence()` in Code Using Native Resources

An object may be treated as no longer reachable earlier than the last line where a programmer expects it to be live, due to compiler liveness optimizations. When a method is using a native handle managed by `Cleaner`, you must ensure the owner object remains reachable until the native operation finishes.

`Reference.reachabilityFence(obj)` creates a guarantee point ensuring the object remains strongly reachable at least up to the fence call:

```java
import java.lang.ref.Reference;

final class NativeBuffer {
    private final long handle;

    void process() {
        try {
            NativeApi.process(handle);
        } finally {
            Reference.reachabilityFence(this);
        }
    }
}
```

This is a conceptual example for a class using `Cleaner` to manage `handle`. The fence must be placed after the last operation that could use the native resource. It does not close the resource, does not replace `close()`, and does not keep the object alive indefinitely.

Use `reachabilityFence` only when there is a concrete reachability/lifetime concern in a native resource design; there is no need to add it to every Java method.

## 10. Choosing a Mechanism by Resource Type

| Scenario | Primary Mechanism | Role of Automatic Cleanup |
|---|---|---|
| Files, sockets, streams, JDBC connections | `AutoCloseable` and try-with-resources | Should not wait for GC to close |
| Scoped locks, transactions, or sessions | Explicit `close`/`commit`/`rollback` API | `Cleaner` does not replace transaction semantics |
| Native handles owned by Java wrappers | Explicit `close()`; optional `Cleaner` fallback | `Cleaner` frees if caller forgets `close` |
| Native memory or buffers managed by libraries | Explicit ownership API, `close()`; `Cleaner` if appropriate | Avoid double free and retaining referent in cleanup action |
| Cleanup systems needing custom queues/scheduling | `PhantomReference` + `ReferenceQueue` | Worker manages independent lifecycle |
| Objects owning no off-heap resources | No finalizer needed | GC reclaims object memory automatically |

## 11. Migration Roadmap for a Class Overriding `finalize()`

Suppose a legacy class owns a native handle and currently releases it only in `finalize()`.

### Step 1: Identify Ownership

- Which resources are created by the class or received from callers?
- Does the class own and have authority to release the resource?
- Can multiple wrappers share one handle?
- Can the handle be closed from multiple threads?
- After closing, which methods must be rejected?

### Step 2: Separate Cleanup State from the Object

Create an independent state object holding the native handle and release logic. The state must have double-close protection and must not reference back to the owner if `Cleaner` is used.

### Step 3: Add `close()` and Implement `AutoCloseable`

Move the required cleanup into `close()`. Define behavior for repeated calls, close errors, and concurrent usage while other methods are operating on the resource.

### Step 4: Update Callers to try-with-resources

```java
try (NativeBuffer buffer = NativeBuffer.allocate(size)) {
    buffer.write(data);
    buffer.flush();
}
```

Audit all exit paths: return, exception, timeout, cancellation, and shutdown. If a resource outlives a single method, ownership must be explicitly transferred to a component managing the longer lifecycle.

### Step 5: Add Cleaner Only When a Fallback Is Needed

If the class manages native memory/handles and callers forgetting to close could cause severe leaks, add `Cleaner` with independent state. Do not use `Cleaner` to replace `close()` in normal code.

### Step 6: Remove the Finalizer and Related APIs

Once callers have migrated to explicit cleanup, delete the `finalize()` override, `super.finalize()` calls, and unnecessary `System.runFinalization()`/`Runtime.runFinalization()` calls. Check whether external dependencies or subclasses override the finalizer.

### Step 7: Run Tests with Finalization Disabled

Run unit, integration, load, and shutdown tests on a supporting JDK:

```bash
java --finalization=disabled -jar application.jar
```

If tests pass only when finalization is enabled, find the missing cleanup path. Do not deploy changes to production before verifying resource counts and memory behavior.

## 12. Finding Finalizers in Source Code and Dependencies

### 12.1. Auditing Source Code

Look for signs such as:

- `protected void finalize()` or `public void finalize()`.
- `@Override` combined with a method named `finalize`.
- `super.finalize()`.
- `System.runFinalization()` and `Runtime.runFinalization()`.
- `MemoryMXBean.getObjectPendingFinalizationCount()`.
- Native/file/socket wrapper classes whose cleanup appears only in a finalizer.

Do not search only application code. Inspect internal libraries, dependencies, subclasses, and plugins.

### 12.2. Compiler Warnings

Compile with deprecation/removal warnings enabled:

```bash
javac -Xlint:deprecation -Xlint:removal -d out src/**/*.java
```

Adjust glob syntax for your shell or build tool. With Maven or Gradle, configure compiler arguments for both main and test sources.

### 12.3. `jdeprscan`

`jdeprscan` can scan classes/JARs for usage of deprecated APIs, including APIs deprecated for removal:

```bash
jdeprscan --release 27 --for-removal --class-path "lib/*" application.jar
```

This illustrative command targets JDK 27; adjust the class path for your actual artifacts. The tool only detects bytecode references to APIs it recognizes; it does not prove cleanup lifecycles are correct and may not detect dynamically generated finalizers or native code performing cleanup.

### 12.4. Checking Dependencies

- Inspect source or bytecode of libraries owning resources.
- Check library release notes when upgrading JDKs.
- Look for finalizers deprecated or removed in JDK APIs.
- Replace legacy dependencies if a finalizer is the only way resources are released and no fix is available.
- Test behavior with finalization disabled, rather than checking compile warnings alone.

## 13. Observing Finalization at Runtime

### 13.1. Pending Finalization Count

`MemoryMXBean.getObjectPendingFinalizationCount()` was previously used to observe the count of objects awaiting finalization. This API was also deprecated for removal in JDK 18. You may encounter it in legacy monitoring tools; do not build new metrics depending on it.

### 13.2. GC Logs and JFR

GC logs and JFR can help correlate GC activity, allocations, and latency, though you should not assume every JDK has the same events or specific fields for finalizers. Inspect the event metadata of the running JDK and use appropriate tools.

If you suspect finalization queue congestion:

- Monitor resource counts such as file descriptors, sockets, and native handles.
- Inspect heap occupancy and object retention.
- Take thread dumps to check whether finalizer/cleanup threads are blocked; thread names depend on the implementation.
- Run tests with finalization disabled to expose dependencies.
- Migrate cleanup to `close`/try-with-resources and compare resource counts under equivalent workloads.

## 14. Common Migration Mistakes

### 14.1. Switching from a Finalizer to Cleaner Without Explicit Close

`Cleaner` still depends on the object becoming phantom reachable and the action being processed afterward. Resources can remain held for a long time. Provide `close()` and use try-with-resources.

### 14.2. Cleaning Action Retains `this`

If a lambda or inner class captures the registered object, `Cleaner` holds a strong reference path to the referent. The object never becomes phantom reachable and automatic cleanup never runs.

Extract cleanup state into a static nested class or independent object that does not retain the owner.

### 14.3. Double Close or Double Free

A caller calling `close()` concurrently with `Cleaner` running its fallback can free the same handle twice if state is not synchronized. Use atomic state/ownership transfer and test for races.

### 14.4. Cleanup Actions Blocking or Throwing

An action waiting on I/O or a lock can delay other actions on the `Cleaner`. Exceptions from actions are not propagated like caller exceptions. Keep actions short, bounded, and free of dependencies on other services.

### 14.5. Relying on Shutdown for Cleanup

There is no guarantee all finalizer/`Cleaner` actions will run when the JVM exits or a process is killed. Shutdown hooks also do not replace per-request resource lifecycle cleanup. Close resources immediately at the owner scope.

### 14.6. Leaving `super.finalize()` After Migration

If a subclass still calls `super.finalize()` with no remaining cleanup logic, it still depends on a deprecated API. After verifying finalization is unneeded, remove the override and the `super` call.

## 15. Migration Workflow Across JDK Versions

1. **Establish the baseline JDK:** record the current JDK vendor/version and target versions.
2. **Scan source code:** find all `finalize()` overrides, `super.finalize()`, `runFinalization`, and pending-finalization metrics.
3. **Scan dependencies:** use compiler warnings, `jdeprscan`, and library release notes.
4. **Inventory resources:** files, sockets, connections, native handles, direct/native memory, and ownership for each type.
5. **Design explicit lifecycles:** `close()`/`AutoCloseable`, try-with-resources, and closed/idempotent state.
6. **Add controlled fallbacks:** use `Cleaner`/`PhantomReference` only if a class owns native resources needing a safety net.
7. **Remove finalizers:** delete overrides and unnecessary finalization APIs after callers have migrated.
8. **Run with finalization disabled:** test on JDK 18+ using `--finalization=disabled`.
9. **Measure resource behavior:** file descriptors, sockets, native memory, buffer pools, threads, and heap before/after workloads.
10. **Verify target JDKs:** check whether APIs remain present, how warning/removal statuses changed, and which class-specific finalizers were removed.
11. **Roll out in stages:** test, staging, canary, then production; retain metrics to detect resource leaks.
12. **Document ownership contracts:** record who opens, who closes, who owns fallbacks, and error behavior on close.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `finalize()` runs right when an object leaves scope | It can only be called after the object becomes unreachable and GC processes it; no timing is guaranteed |
| `System.gc()` guarantees finalizers run | It is only a best-effort GC request, not a cleanup guarantee |
| Finalizers behave like C++ destructors | Java finalization is asynchronous, non-deterministic in timing, and can be disabled or removed |
| Finalizers are called again if an object is resurrected | The JVM calls a finalizer at most once per object |
| Callers receive exceptions thrown in finalizers | Exceptions are ignored per the finalization contract |
| JDK 18 removed `Object.finalize()` | JDK 18 deprecated it for removal; the API still exists in JDK 27 |
| JDK 27 removed all finalization | JDK 27 specifically removed `ThreadPoolExecutor.finalize()`; `Object.finalize()` still exists |
| `Cleaner` guarantees timely cleanup | `Cleaner` runs after phantom reachability; timing is non-deterministic |
| `Cleaner` replaces try-with-resources | `Cleaner` is only a fallback; explicit `close()` releases on scope |
| `PhantomReference.get()` returns the object for cleanup | `get()` always returns `null`; separate cleanup state is required |
| `reachabilityFence()` closes resources | It only keeps the object reachable until the fence point without freeing resources |
| `--finalization=disabled` automatically calls `close()` | Disabling finalization means finalizers are not called; applications must have their own cleanup paths |

## 17. Post-Lesson Self-Check

1. What problem was finalization designed to solve, and why is it unsuitable as a primary lifecycle mechanism?
2. Distinguish an unreachable object, an object pending finalization, and a reclaimed object.
3. Why can finalizers increase heap retention and resource exhaustion?
4. What is resurrection? Why is a finalizer not called a second time after an object is rescued and becomes unreachable again?
5. How are finalizer exceptions handled, and how does this affect observability?
6. How do JDK 9 and JDK 18 differ regarding deprecation vs. deprecation for removal?
7. In JDK 27, does `Object.finalize()` still exist? How has `ThreadPoolExecutor.finalize()` changed?
8. What is `--finalization=disabled` used to test?
9. Why are `AutoCloseable` and try-with-resources better suited for files, sockets, and connections?
10. Why must a `Cleaner` action not retain a reference to the registered object?
11. When should you use `Cleaner`, and when should you use `PhantomReference` directly?
12. What problem does `Reference.reachabilityFence()` solve in code using native handles?
13. How do you use `jdeprscan` and compiler warnings to detect finalization dependencies?
14. Which resource metrics should be monitored when running tests with finalization disabled?

## References

- [JEP 421: Deprecate Finalization for Removal](https://openjdk.org/jeps/421)
- [Java SE 27 API: `Object.finalize()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#finalize())
- [Java SE 27 API: `AutoCloseable`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE 27 API: `Cleaner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/Cleaner.html)
- [Java SE 27 API: `PhantomReference`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/PhantomReference.html)
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle JDK 18 Release Notes: JEP 421](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html)

## Key Takeaways

Finalization was historically a fallback mechanism to clean up objects after they became unreachable, but its execution timing is non-deterministic, it can prolong object lifetimes, cause blocking/deadlocks, ignore exceptions, and allow resurrection. `Object.finalize()` was deprecated in JDK 9 and deprecated for removal in JDK 18; JDK 18 added `--finalization=disabled` for testing. As of JDK 27, `Object.finalize()` still exists and finalization remains enabled by default, though `ThreadPoolExecutor.finalize()` specifically has been removed. Do not predict a release that removes the entire mechanism unless officially announced. Migrate resources to `AutoCloseable`/`try-with-resources` for explicit closing; use `Cleaner` or `PhantomReference` only as fallbacks for native resources with independent cleanup state, without capturing the referent, and with double-free protection. Scan source/dependencies, run tests with finalization disabled, measure file descriptors/native memory, and verify lifecycles on the target JDK before deployment.
