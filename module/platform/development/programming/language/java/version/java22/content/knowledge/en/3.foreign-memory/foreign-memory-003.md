# Arena.ofConfined, Arena.ofShared, Arena.ofAuto, and Arena.global: Ownership and Lifetime

## 1. What Does Arena Manage?

The Foreign Function and Memory API (FFM API) allows Java to work with memory located outside the JVM heap through `MemorySegment`. When allocating native memory, a program must determine how long the memory exists and which threads are permitted to access it. `Arena` solves both problems.

`Arena` belongs to the `java.lang.foreign` package and implements both `SegmentAllocator` and `AutoCloseable`. Each arena has a scope; `MemorySegment` instances allocated from that arena are attached to this scope. The arena governs when the scope remains valid, the thread-access rules, and how the underlying memory is released.

JEP 454 finalized the Foreign Function and Memory API in Java 22. Therefore, the examples in this article use the official API from Java 22 onward, without needing to enable preview features. Oracle's documentation in current Java versions continues to use the four arena creation methods below.

## 2. Comparing the Four Types of Arenas

| Arena type | Created with | Segment access permission | Who frees the memory? | Can `close()` be called? |
|---|---|---|---|---|
| Confined | `Arena.ofConfined()` | Owner thread only | Owner thread explicitly closes | Yes, owner thread only |
| Shared | `Arena.ofShared()` | Any thread | A thread explicitly closes | Yes, any thread |
| Automatic | `Arena.ofAuto()` | Any thread | Garbage Collector, once arena and segments are no longer reachable | No; throws `UnsupportedOperationException` |
| Global | `Arena.global()` | Any thread | Not freed during process lifetime | No; throws `UnsupportedOperationException` |

Both `ofConfined()` and `ofShared()` have finite lifetimes managed by the program. `ofAuto()` also has a finite lifetime, but the reclamation time is decided by the GC. `global()` has an unbounded lifetime and memory allocated from it is never reclaimed.

## 3. Arena.ofConfined(): One Thread Owns and Closes the Arena

`Arena.ofConfined()` creates an arena bound to the thread calling the factory method. This thread is the *owner thread*. Only the owner thread may access segments belonging to the arena, and only the owner thread may close the arena.

This is the right choice when memory is used only within a synchronous task on a single thread. It can be combined with `try-with-resources` to guarantee the memory is released upon leaving the block:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ConfinedExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment numbers = arena.allocate(
                    2L * Integer.BYTES,
                    Integer.BYTES);

            numbers.set(ValueLayout.JAVA_INT, 0, 10);
            numbers.set(ValueLayout.JAVA_INT, Integer.BYTES, 20);

            int first = numbers.get(ValueLayout.JAVA_INT, 0);
            int second = numbers.get(ValueLayout.JAVA_INT, Integer.BYTES);
            System.out.println(first + second); // 30
        }
        // The arena is closed here; the native memory is released.
    }
}
```

When `try` ends, `close()` is invoked. The arena's scope expires and all segments attached to that scope are invalidated. If a `MemorySegment` reference is retained and accessed after the arena has closed, the access fails with `IllegalStateException`.

If another thread attempts to access a confined arena's segment or attempts to close the arena, Java reports `WrongThreadException`. Therefore, do not pass a confined arena's segment to a task running on another thread.

## 4. Arena.ofShared(): Multiple Threads Accessing Together

`Arena.ofShared()` creates an arena with no owner thread. Segments allocated from this arena can be accessed by any thread. Any thread can also call `close()`; closing a shared arena is guaranteed to be safe and atomic.

The example below writes data on the current thread, hands the segment to an asynchronous task to read, and waits for the task to complete before closing the arena:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.CompletableFuture;

public class SharedExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment value = arena.allocate(
                    Integer.BYTES,
                    Integer.BYTES);

            value.set(ValueLayout.JAVA_INT, 0, 42);

            CompletableFuture<Integer> result = CompletableFuture.supplyAsync(
                    () -> value.get(ValueLayout.JAVA_INT, 0));

            System.out.println(result.join()); // 42
        }
        // The task has completed before the arena is closed.
    }
}
```

`ofShared()` addresses cross-thread access and allows explicit lifetime management. It does not automatically synchronize the data that threads read or write concurrently. If multiple threads can update the same memory region, the program must still design an appropriate synchronization mechanism to avoid race conditions and guarantee data visibility ordering.

Only close the arena after all operations using its segments have finished. If a segment is being accessed concurrently during certain native operations, `close()` may fail with `IllegalStateException`; being accessible from multiple threads does not mean it can be reclaimed while an operation is still in progress.

## 5. Arena.ofAuto(): Letting the Garbage Collector Manage Reclamation Timing

`Arena.ofAuto()` creates an arena whose lifetime is managed by the Garbage Collector. Segments belonging to the arena can be accessed from any thread. The underlying memory is reclaimed at an unspecified time after the arena and all segments allocated from it are no longer reachable.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class AutomaticExample {
    public static void main(String[] args) {
        MemorySegment data = Arena.ofAuto().allocate(
                Integer.BYTES,
                Integer.BYTES);

        data.set(ValueLayout.JAVA_INT, 0, 2026);
        System.out.println(data.get(ValueLayout.JAVA_INT, 0));

        // Once data and related references are no longer reachable,
        // the memory may be reclaimed by GC at a later time.
    }
}
```

You cannot call `close()` on an automatic arena; doing so throws `UnsupportedOperationException`. Because the GC decides when to reclaim, the program cannot control the exact moment native memory is returned to the operating system. Therefore, automatic arenas fit data whose lifetime aligns with Java object reachability and does not require deallocation at a specific moment.

Do not choose `ofAuto()` merely to avoid writing `try-with-resources` for large or frequently allocated native memory. If the application needs to bound native memory usage or release it immediately after a task, prefer an explicitly closeable arena.

## 6. Arena.global(): Unbounded Lifetime

`Arena.global()` returns a shared global arena. Segments allocated from this arena can be accessed by any thread, but the underlying memory is never freed during the process lifetime. Calling `close()` throws `UnsupportedOperationException`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

public class GlobalExample {
    // The segment lives for the lifetime of the process.
    private static final MemorySegment SHARED_BLOCK =
            Arena.global().allocate(256, 8);

    public static MemorySegment sharedBlock() {
        return SHARED_BLOCK;
    }
}
```

The global arena can be used for small native data that genuinely needs to persist long-term and be shared across threads. Do not use it for per-request data, large files, temporary buffers, or memory that should be released when a task finishes. Those allocations will accumulate until the process terminates.

## 7. What Happens When Closing an Arena?

For confined and shared arenas, `close()` terminates the scope. After a successful close:

1. Every `MemorySegment` attached to that scope is no longer valid to access.
2. The underlying native memory regions are released.
3. Subsequent attempts to access invalidated segments fail with `IllegalStateException`.
4. Calling `close()` a second time also fails with `IllegalStateException`; closing an arena is not idempotent.

You can check scope status with `arena.scope().isAlive()`, though you should normally manage lifetime with `try-with-resources` so that segment usage scope matches the arena's live scope.

The following example illustrates accessing after closing:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ClosedArenaExample {
    public static void main(String[] args) {
        MemorySegment data;

        try (Arena arena = Arena.ofConfined()) {
            data = arena.allocate(Integer.BYTES, Integer.BYTES);
            data.set(ValueLayout.JAVA_INT, 0, 7);
        }

        // Scope is closed; this operation throws IllegalStateException.
        System.out.println(data.get(ValueLayout.JAVA_INT, 0));
    }
}
```

For a confined arena, `close()` must run on the owner thread. For a shared arena, any thread can close it. For automatic and global arenas, no explicit close operation is supported.

## 8. Choosing an Arena by Lifetime and Ownership

| Application need | Suitable choice | Reason |
|---|---|---|
| A native memory processing task on a single thread | `Arena.ofConfined()` | Simple ownership, deterministic release via `close()`. |
| Multiple threads need shared access to a segment | `Arena.ofShared()` | No owner-thread restriction, can be closed explicitly when tasks finish. |
| Memory with reachability-based lifetime without needing exact-time release | `Arena.ofAuto()` | GC manages reclamation automatically; segments are accessible from multiple threads. |
| Small memory region needed until process termination | `Arena.global()` | Unbounded lifetime, accessible from any thread. |

Some practical guidelines:

- Start with `Arena.ofConfined()` if the segment is used only within a single synchronous task. It is easy to control and generally has lower management overhead than a shared arena.
- Use `Arena.ofShared()` only when sharing segments across multiple threads is required. Wait for tasks to finish before closing the arena.
- Choose `Arena.ofAuto()` when non-deterministic GC reclamation timing is acceptable; do not rely on it to satisfy immediate native memory deallocation requirements.
- Use `Arena.global()` very sparingly because allocated memory cannot be reclaimed before the process ends.
- Do not access a segment after its scope has expired, and do not allow native code to retain a memory address past the lifetime of the arena owning that memory.

## 9. Scope of the Currently Applicable API

The Foreign Function and Memory API became an official API in Java 22 via JEP 454. The methods used in this article are `Arena.ofConfined()`, `Arena.ofShared()`, `Arena.ofAuto()`, and `Arena.global()` in the `java.lang.foreign` package.

The examples do not use API names from earlier FFM preview rounds such as `Arena.openConfined()`, `Arena.openShared()`, or `ResourceScope`. When working with modern Java projects, follow the standardized `Arena` and `MemorySegment` APIs, and check your project's target JDK version.

## 10. References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — status and goals of the API finalized in Java 22.
- [Java SE 22 API: Arena](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html) — specification of arena creation methods, scope, and closing rules.
- [Java SE 26 API: Arena](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Arena.html) — current API, including thread access rules and lifetime of each arena type.
- [Oracle Java SE 25: Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/25/core/memory-segments-and-arenas.html) — practical guide to allocating, accessing, and releasing native memory.
