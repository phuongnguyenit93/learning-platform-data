# Confined and Shared Arenas and Thread Access Permissions

`Arena` in the Foreign Function & Memory API (FFM API) manages the lifecycle of native memory represented by `MemorySegment`. In addition to when memory is freed, Arena governs which threads are permitted to access allocated segments. Two kinds that must be clearly distinguished are `Arena.ofConfined()` and `Arena.ofShared()`:

- **Confined arena** is bound to an owner thread. Only the thread that created the arena can allocate, access segments, and close that arena.
- **Shared arena** has no owner thread. Multiple threads can access segments; any thread can close the arena.

Choosing the right kind of Arena helps catch wrong-thread access bugs and use-after-free bugs. However, a shared arena only permits access from multiple threads; it does not automatically synchronize data or prevent data races.

## API Status and Versions

The FFM API evolved through preview releases before becoming an official API:

| Java Version | JEP | Status |
|---|---|---|
| Java 14 | JEP 370 | Foreign-Memory Access API, first incubator |
| Java 15 | JEP 383 | Foreign-Memory Access API, second incubator |
| Java 16 | JEP 393 | Foreign-Memory Access API, third incubator |
| Java 17 | JEP 412 | Foreign Function & Memory API, fourth incubator |
| Java 18 | JEP 419 | Fifth incubator |
| Java 19 | JEP 424 | First preview |
| Java 20 | JEP 434 | Second preview |
| Java 21 | JEP 442 | Third preview |
| Java 22 | JEP 454 | Final, no longer preview |

JEP 389 introduced the Foreign Linker API in Java 16 as a complementary incubator branch for calling native functions; it was merged into the FFM API trajectory in subsequent releases. The table above traces the evolution of the Foreign-Memory Access / Foreign Function & Memory API.

In Java 23 and subsequent modern JDKs, `Arena`, `MemorySegment`, `MemoryLayout`, and FFM API components belong to the `java.lang.foreign` package in the `java.base` module. Examples in this article use the stable API from Java 22 and later; `--enable-preview` or `--add-modules` is not required.

## How Do Arena and MemorySegment Work Together?

`MemorySegment` represents a contiguous memory region. The memory can reside on the Java heap (*heap segment*) or outside the Java heap (*native segment*). Arena is typically used to allocate and manage the lifecycle of native segments.

Each segment has three important bounds:

1. **Spatial bounds:** the segment's address and size constrain the byte range the program is allowed to read or write.
2. **Temporal bounds:** the segment is accessible only while its associated scope remains *alive*. Closing the Arena invalidates all segments belonging to that scope.
3. **Thread-confinement checks:** native segments can be accessed only from threads compatible with the type of Arena that allocated them.

All segments allocated by the same Arena share that Arena's scope. Therefore, closing the Arena invalidates all associated segments, including slices created from the original segments.

```text
Arena
  |
  +-- scope (lifetime)
        |
        +-- MemorySegment A
        |      +-- slice A1
        |      +-- slice A2
        |
        +-- MemorySegment B

arena.close()
  -> scope is no longer alive
  -> A, A1, A2, and B are all inaccessible
  -> native memory region is freed
```

## Comparing Arena Types

The FFM API provides four ways to create or obtain an Arena:

| Type | Creation | Access Permissions | Lifecycle | Manual Close |
|---|---|---|---|---|
| Confined | `Arena.ofConfined()` | Owner thread only | Bounded, application-managed | Yes, owner thread only |
| Shared | `Arena.ofShared()` | Any thread | Bounded, application-managed | Yes, any thread |
| Automatic | `Arena.ofAuto()` | Any thread | GC-managed; deallocation timing non-deterministic | No, `close()` throws `UnsupportedOperationException` |
| Global | `Arena.global()` | Any thread | Unbounded; memory is not freed during process lifetime | No, `close()` throws `UnsupportedOperationException` |

`ofConfined()` and `ofShared()` are appropriate when you need to control when memory is freed. `ofAuto()` and `global()` are special options; they do not replace the deterministic lifecycle management of the two closeable Arena types.

## Confined Arena: One Owner Thread Manages the Entire Lifecycle

When `Arena.ofConfined()` is called, the calling thread becomes the owner. Only that thread can:

- Allocate segments from the Arena.
- Read or write native segments allocated by the Arena.
- Close the Arena via `close()`.

If another thread accesses a segment, calls `allocate()`, or calls `close()` on a confined arena, the API throws `WrongThreadException`. This rule helps catch early when a native memory region is used outside its owning thread.

### Example: Allocating and Accessing on the Same Thread

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ConfinedArenaDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);

            System.out.println(value);
        }
        // close() is called automatically on the owner thread.
    }
}
```

Output:

```text
42
```

`try-with-resources` calls `arena.close()` upon exiting the `try` block. The scope expires and native memory is freed right at this boundary. This is the right management approach for temporary buffers used within a single synchronous operation.

### Do Not Pass a Confined Segment to Another Thread

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

    executor.submit(() ->
            segment.get(ValueLayout.JAVA_INT, 0)
    ).get(); // Wrong: task runs on a thread other than owner
}
```

`Future.get()` may wrap `WrongThreadException` in `ExecutionException`, because the read operation runs on a worker thread. Passing a `MemorySegment` reference to another thread does not transfer Arena ownership.

If the work must run on an executor, create the confined arena directly inside the task so the worker thread becomes the owner itself:

```java
executor.submit(() -> {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
        segment.set(ValueLayout.JAVA_INT, 0, 42);
        return segment.get(ValueLayout.JAVA_INT, 0);
    }
});
```

In this example, allocation, access, and close all happen on the same worker thread. Only an ordinary Java result is returned to the calling thread.

## Shared Arena: Allowing Multiple Threads to Access

`Arena.ofShared()` is not tied to an owner thread. Segments allocated from a shared arena can be read or written by multiple threads; any thread can call `close()`.

This is appropriate when you need to:

- Share a native memory region across workers.
- Split a segment into non-overlapping slices for parallel processing.
- Pass a buffer to an executor task or coordinate across multiple threads.
- Maintain a bounded lifetime and actively free memory once all work completes.

### Example: Worker Writes, Owner Reads the Result

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SharedArenaDemo {
    public static void main(String[] args) throws Exception {
        try (Arena arena = Arena.ofShared();
             ExecutorService workers = Executors.newFixedThreadPool(2)) {

            MemorySegment segment = arena.allocate(
                    ValueLayout.JAVA_INT.byteSize(),
                    ValueLayout.JAVA_INT.byteAlignment()
            );

            Future<?> writeTask = workers.submit(() ->
                    segment.set(ValueLayout.JAVA_INT, 0, 2026)
            );

            writeTask.get();

            int value = segment.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        }
    }
}
```

Output:

```text
2026
```

`ExecutorService` is declared after the Arena so it closes before the Arena closes. `Future.get()` waits for the write task to complete; then the main thread reads the value. Upon exiting the `try` block, the executor shuts down first, and then the Arena frees native memory.

### Splitting a Segment into Independent Regions

If multiple threads need to process the same buffer, it can be split into non-overlapping slices:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment all = arena.allocate(1024, 8);

    MemorySegment firstHalf = all.asSlice(0, 512);
    MemorySegment secondHalf = all.asSlice(512, 512);

    // Worker A operates only on firstHalf.
    // Worker B operates only on secondHalf.
    // Wait for both workers to finish before closing the arena.
}
```

Each slice has its own spatial bounds while inheriting temporal bounds and thread access permissions from the original segment. Non-overlapping regions help avoid data contention if each worker accesses only its own slice.

## Shared Does Not Mean Automatically Thread-Safe for Data

A shared arena allows multiple threads to access the same segment. It does not automatically add locks, turn `get()`/`set()` into atomic operations, or prevent two threads from overwriting each other's data.

For example, if two threads concurrently execute:

```java
int value = segment.get(ValueLayout.JAVA_INT, 0);
segment.set(ValueLayout.JAVA_INT, 0, value + 1);
```

this is a read–modify–write sequence. Two threads can read the same value and then write the same result, losing one increment. A shared arena does not solve this race condition.

Choose an appropriate synchronization strategy:

- Use `Lock` or `synchronized` when multiple operations must execute as a critical section.
- Use `VarHandle` with appropriate atomic/volatile access modes when supported by the layout, alignment, and data type.
- Split the segment into non-overlapping slices so each worker owns a separate data region.
- Design one thread to write and the remaining threads to read only after a clear result-publication mechanism.

If multiple threads access a native library concurrently, you must also follow that library's synchronization rules. Access permitted by the Arena does not prove a native function is safe to call concurrently.

## Closing a Shared Arena and Coordinating with Workers

Any thread can call `close()` on a shared arena. When `close()` completes normally:

1. The Arena's scope is no longer alive.
2. All segments allocated from the Arena become invalid.
3. The corresponding native memory region is freed.

Do not close the Arena while workers or native calls still need the segment. Stop accepting new work, wait for Futures/tasks/native calls to finish, and only then close the Arena. Javadoc specifies that `close()` may throw `IllegalStateException` if the Arena is already closed or if an associated segment is currently being accessed concurrently, such as via a restricted downcall method handle.

`close()` is not an idempotent operation: calling it a second time on an already-closed Arena throws `IllegalStateException`. Therefore, assign one clear owner responsible for closing the Arena and avoid multiple threads closing it along independent execution paths.

Example of the lifecycle order to preserve:

```text
1. Create shared arena
2. Allocate segment
3. Pass segment to workers
4. Stop submitting new tasks
5. Wait for workers and native operations to complete
6. Close shared arena
7. Do not reuse allocated segments or slices
```

## Distinguishing Native Segment and Heap Segment Access Permissions

Confined/shared rules apply to native segments allocated from the corresponding Arena. Heap segments created from Java arrays can be accessed from any thread:

```java
int[] values = {10, 20, 30};
MemorySegment heapSegment = MemorySegment.ofArray(values);
```

`heapSegment` is backed by memory on the Java heap and is not restricted by the owner thread of a confined arena. However, multiple threads concurrently reading/writing the array must still obey normal Java data synchronization rules. Thread-accessible does not mean race-free.

| Segment | Thread Access Permissions | Who Manages Lifecycle? |
|---|---|---|
| Native segment from confined arena | Owner thread only | Owner calls `close()` |
| Native segment from shared arena | Any thread | Any thread calls `close()` |
| Native segment from automatic arena | Any thread | GC-managed |
| Native segment from global arena | Any thread | Not freed during process lifetime |
| Heap segment from `MemorySegment.ofArray()` | Any thread | Java heap/GC manages the underlying array |

## When to Choose Confined vs. Shared?

| Scenario | Choice | Reason |
|---|---|---|
| A method allocates a buffer, calls a native function, then reads the result | `Arena.ofConfined()` | One thread controls the entire lifecycle, deterministic deallocation |
| Each executor task allocates and uses native memory itself | Confined arena created inside the task | The worker owns and closes its own memory |
| Multiple workers need to read/write the same native buffer | `Arena.ofShared()` | Permits multithreaded access; separate data synchronization needed |
| Multiple workers process different regions of one buffer | Shared arena + slices | Divides region ownership to reduce races |
| Want GC to decide when native memory is reclaimed | `Arena.ofAuto()` | Multithreaded access but no deterministic close point |
| Need memory that persists for the entire process | `Arena.global()` | Cannot be closed; must weigh the risk of holding memory too long |

Prefer a confined arena when the work can finish on a single thread. Use a shared arena when you genuinely need to pass segments across threads and have established how to coordinate access and close timing.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Accessing a confined segment from another worker | `WrongThreadException` | Create the arena inside the worker or use a shared arena |
| Closing a confined arena from another thread | `WrongThreadException` | The owner thread must close it |
| Using a segment after the Arena has closed | `IllegalStateException` | Do not let segments escape the Arena's lifecycle; close after all consumers finish |
| Assuming a shared arena automatically synchronizes data | Data race, lost updates, or inconsistent data | Use locks, atomic VarHandle, or non-overlapping slices |
| Closing a shared arena while workers still use the segment | Workers can encounter access errors; `close()` can fail during concurrent access | Stop and wait for workers/native operations before closing |
| Calling `close()` twice | `IllegalStateException` | Manage a single closing point |
| Using global arena for temporary buffers | Native memory is never freed during process lifetime | Use confined/shared with try-with-resources |
| Treating `ofAuto()` like an Arena with deterministic close | `close()` throws `UnsupportedOperationException`; reclamation timing depends on GC | Use only when GC-managed lifecycle is acceptable |

## Compiling and Running

The FFM API has been an official API since Java 22. Examples using `Arena`, `MemorySegment`, and `ValueLayout` compile on Java 22 and later without enabling preview:

```bash
javac --release 22 ArenaThreadDemo.java
java ArenaThreadDemo
```

`--enable-preview` or `--add-modules` is unnecessary because the FFM API resides in `java.base`. If a program calls restricted native-access operations, check the native access requirements of the JDK in use; that requirement is independent of choosing a confined or shared arena.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — finalizes the FFM API in Java 22.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — confined/shared/automatic/global arenas, owner thread, scope, allocation, and close.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — heap/native segments, spatial/temporal bounds, thread confinement, slicing, and access operations.
- [Java SE 27 Guide: Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html) — native memory lifecycles, Arena types, and management with try-with-resources.
- [Java SE 27 Guide: Slicing Memory Segments](https://docs.oracle.com/en/java/javase/27/core/slicing-memory-segments.html) — dividing segments and parallel processing on non-overlapping regions.
