# Spatial Safety, Temporal Safety, and Thread Access Confinement

The Foreign Function & Memory API (FFM) provides a way to work with off-heap memory and invoke native code using structured Java data types. This API was finalized in JDK 22 through JEP 454 and remains the standard API in modern Java. When using FFM, three safety questions must be answered clearly: how many bytes an operation is permitted to access, how long the memory stays alive, and which threads are allowed to access that memory.

These three questions correspond to three core mechanisms of the API:

- **Spatial safety:** `MemorySegment` bounds the byte range that read or write operations are allowed to access.
- **Temporal safety:** `Arena` manages when memory is created and released; segments expire when the arena closes.
- **Thread confinement:** the arena determines whether a segment can be accessed only from a single thread or shared among multiple threads.

The examples in this article use the official API in package `java.lang.foreign`, which compiles on JDK 22 or later without enabling preview features for FFM.

## 1. Relationship Between MemorySegment and Arena

A `MemorySegment` is a memory region of defined size. A segment can represent native memory, part of a heap array, a buffer, or memory mapped from a file. The API provides size information and validates access operations against segment boundaries.

`Arena` manages the lifetime of segments allocated from it. When an arena closes, segments attached to that arena are no longer permitted to be accessed. Therefore, a segment and an arena should be viewed as a pair: the segment is the memory to use, and the arena is the lifetime owner of that memory.

`MemoryLayout` and `ValueLayout` describe how data inside a segment is interpreted, including size, value type, byte order, and alignment. Using layouts makes code express intent clearly and avoids calculating sizes from scattered constants.

| Component | Responsibility |
| --- | --- |
| `MemorySegment` | Represents a sized memory region and provides read, write, and slicing operations. |
| `Arena` | Allocates memory and controls when segments remain valid. |
| `MemoryLayout` | Describes the structure, size, and alignment of a data region. |
| `ValueLayout` | Describes a single value such as `JAVA_INT`, `JAVA_LONG`, or `JAVA_BYTE`. |

## 2. Spatial Safety: Bounding the Accessible Byte Range

Every `MemorySegment` has a defined `byteSize()`. When reading or writing, the API verifies whether the byte range required by the layout lies completely inside the segment. If an operation exceeds the bounds, the API throws `IndexOutOfBoundsException` instead of allowing Java code to read or write arbitrarily into adjacent memory.

The following example allocates 16 bytes, writes an integer at offset 0, and creates a slice covering only the first 4 bytes:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class SegmentBoundsExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(16, 8);

            segment.set(ValueLayout.JAVA_INT, 0, 2026);
            int year = segment.get(ValueLayout.JAVA_INT, 0);
            System.out.println(year);

            MemorySegment firstInt = segment.asSlice(
                    0, ValueLayout.JAVA_INT.byteSize());
            System.out.println(firstInt.get(ValueLayout.JAVA_INT, 0));
        }
    }
}
```

`asSlice(offset, size)` creates a new segment referencing the same underlying memory but with smaller bounds. In this example, `firstInt` permits accessing only the first 4 bytes. A slice does not copy data and still depends on the lifetime of the arena that allocated the original segment.

Bounds checking can be observed using an offset that is valid for alignment but exceeds the segment size:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16, 8);

    try {
        // Offset 16 is right after the segment; an int needs 4 more bytes.
        segment.get(ValueLayout.JAVA_INT, 16);
    } catch (IndexOutOfBoundsException ex) {
        System.out.println("Out-of-bounds access was rejected");
    }
}
```

The layout participates in the check: the operation must have enough bytes for the data type being read or written. When designing complex structures, describe the structure with `MemoryLayout` rather than manually deducing offsets and sizes in multiple places.

## 3. Temporal Safety: Segments Are Valid Only While the Arena Is Open

Native memory is not reclaimed by the usual garbage collection mechanism of Java objects. If native memory is allocated and forgotten, the process can consume ever-increasing off-heap memory. If released too early, code might continue using an invalid memory region.

`Arena` solves the lifetime problem with a clear ownership boundary. For a closeable arena, calling `close()` ends the validity of segments belonging to the arena. `try`-with-resources is the common way to ensure the arena is closed even when the task throws an exception:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class SegmentLifetimeExample {
    public static void main(String[] args) {
        MemorySegment segment;

        try (Arena arena = Arena.ofConfined()) {
            segment = arena.allocate(ValueLayout.JAVA_LONG);
            segment.set(ValueLayout.JAVA_LONG, 0, 9_000_000_000L);
            System.out.println(segment.get(ValueLayout.JAVA_LONG, 0));
        }

        // Arena is closed: the segment is no longer allowed to be accessed.
        try {
            segment.get(ValueLayout.JAVA_LONG, 0);
        } catch (IllegalStateException ex) {
            System.out.println("Segment has expired");
        }
    }
}
```

After `arena.close()` finishes, accessing the segment fails with `IllegalStateException`. Closing the arena also releases the native resources managed by the arena. This is temporal protection: even when the offset is within bounds, access is rejected if the memory's lifetime has ended.

A common design mistake is returning a segment allocated inside a closed local arena:

```java
// Do not use this pattern: the segment is returned after the arena has closed.
static MemorySegment createInvalidSegment() {
    try (Arena arena = Arena.ofConfined()) {
        return arena.allocate(64, 8);
    }
}
```

If a segment needs to outlive the method that creates it, let the caller own the arena and pass the arena into the allocation method:

```java
static MemorySegment allocateBuffer(Arena arena, long size) {
    return arena.allocate(size, 8);
}

public static void main(String[] args) {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment buffer = allocateBuffer(arena, 64);
        // buffer remains valid within the arena's scope.
    }
}
```

This ownership rule lets readers identify who is responsible for closing the memory and until when the segment may be used.

## 4. Thread Access Confinement

A live segment and a valid offset are not enough to let every thread access it. The arena also governs thread accessibility. FFM provides arena types suited to different usage models:

| Arena creation | Threads allowed to access segments | Lifetime management |
| --- | --- | --- |
| `Arena.ofConfined()` | Only the thread that created the arena. | Explicit close; usually closed in `try`-with-resources on the owning thread. |
| `Arena.ofShared()` | Accessible from multiple threads. | Explicit close; must ensure threads using segments have finished before closing. |
| `Arena.ofAuto()` | Accessible from multiple threads. | Reclaimed automatically by GC reachability; reclamation time is non-deterministic. |
| `Arena.global()` | Accessible from multiple threads. | Process-wide lifetime; cannot be closed. |

### Confined Arena

`Arena.ofConfined()` is the right choice for local allocation in a synchronous task. Segments created by this arena may be accessed only from the thread owning the arena. If another thread tries to read or write the segment, the API throws `WrongThreadException`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.foreign.WrongThreadException;

public class ThreadConfinementExample {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
            segment.set(ValueLayout.JAVA_INT, 0, 22);

            Thread worker = Thread.ofPlatform().start(() -> {
                try {
                    segment.get(ValueLayout.JAVA_INT, 0);
                } catch (WrongThreadException ex) {
                    System.out.println("Another thread cannot access this segment");
                }
            });

            worker.join();
        }
    }
}
```

The example keeps the arena open until `worker.join()` finishes. The error in the example occurs because the thread lacks permission to access the segment, not because the segment was closed.

### Shared Arena

When multiple threads genuinely need to access the same native memory region, use `Arena.ofShared()`:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment sharedSegment = arena.allocate(ValueLayout.JAVA_INT);
    // sharedSegment can be passed to other threads within this scope.
    // Close the arena only after all threads using the segment have finished.
}
```

A shared arena permits access from multiple threads; it does not automatically make the data thread-safe. If multiple threads write to the same memory region concurrently, the application must still use locks, synchronization mechanisms, or appropriate coordination to avoid race conditions. Cross-thread accessibility and atomicity of data operations are two separate concerns.

## 5. Choosing an Arena by Lifetime and Execution Model

In real applications, choosing an arena should start from asking who uses the segment and who decides when it is released:

- **Short tasks running on a single thread:** prefer `Arena.ofConfined()` and `try`-with-resources. This is usually the simplest option with deterministic release timing and clear access boundaries.
- **Tasks shared across multiple threads:** use `Arena.ofShared()`. The owner must wait for tasks to finish before closing the arena.
- **Data whose lifetime ties to GC reachability:** `Arena.ofAuto()` enables automatic reclamation, but is unsuitable when the application needs to release native memory at an exact time.
- **Data intentionally persisting for the entire process:** `Arena.global()` can fit shared data with an application-wide lifetime. Do not use it for temporary allocations because the arena cannot be closed to reclaim early.

`Arena.ofAuto()` and `Arena.global()` are not replacements for explicit lifetime management. For sizable native buffers or resources that must be released immediately after an operation, closeable arenas generally yield more predictable memory control.

## 6. Safety Boundaries to Understand Accurately

FFM's checks protect operations performed through `MemorySegment`, but they cannot turn native code into completely safe code. When calling native libraries, the application must still ensure the contract between Java and native code is accurate:

1. **Sizes must match the actual memory region.** If a segment is declared larger than the actual allocation, an operation within segment bounds can still touch an invalid address. FFM cannot infer the true size of an arbitrary pointer on its own.
2. **Layouts must match the ABI and native structures.** Incorrect data types, byte orders, alignments, or offsets can cause the native library to misinterpret data.
3. **Native code can access memory outside Java's checks.** A C/C++ function receiving a pointer can write out of bounds or retain the pointer after the arena closes. Java cannot prevent an external library from violating that contract.
4. **Shared memory still needs synchronization.** A shared arena only relaxes access rights across threads; it does not provide locks, memory ordering, or atomicity for reads/writes.
5. **Do not close an arena while tasks are still using segments.** Especially with asynchronous tasks, task completion or cancellation must be managed before releasing memory.

Therefore, keep native interactions in a layer with clear responsibilities, use layouts to describe data, bound segments to known sizes, and manage arenas according to task lifetimes.

## 7. Safe Design Checklist

- Allocate via `Arena` and choose the arena type based on the actual threading model.
- Use `ValueLayout` or `MemoryLayout` matching the data to be read or written.
- Use `asSlice` to give each component only the memory range it needs.
- Use `try`-with-resources for arenas with finite lifetimes.
- Do not return or store segments after the arena owning them has closed.
- With a shared arena, wait for all tasks using the segments to complete before closing.
- Synchronize data yourself if multiple threads concurrently read/write mutable memory.
- Verify sizes, layouts, alignments, and pointer lifetimes at the boundary with native libraries.

When all three conditions—bounds, lifetime, and threading—are designed together, `MemorySegment` helps Java code work with native memory in a controlled manner. These checks substantially reduce memory access bugs on the Java side, while the contract with native libraries must still be carefully designed and verified.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — API finalized in JDK 22.
- [Arena, Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html) — arena types, allocation, and lifetime management.
- [MemorySegment, Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html) — size, slicing, and segment access operations.
- [MemoryLayout, Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — describing memory structure and alignment.
- [ValueLayout, Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/ValueLayout.html) — layouts for Java primitive values.
