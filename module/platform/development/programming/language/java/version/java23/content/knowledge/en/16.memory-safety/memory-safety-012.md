# Testing Out-of-Bounds, Use-After-Close, and Wrong-Thread Access

The Foreign Function & Memory API (FFM) provides `MemorySegment` to access heap or native memory within a bounded region. Every read/write operation is checked against three independent conditions: the address must lie within the allocated memory region, the memory region's lifetime must still be valid, and the current thread must be permitted to access that segment.

Three key test categories correspond to these three conditions:

- Out-of-bounds spatial access must be blocked with `IndexOutOfBoundsException`.
- Accessing a segment after its scope has expired must be blocked with `IllegalStateException`.
- Accessing a native segment belonging to a confined arena from a thread other than the owner must be blocked with `WrongThreadException`.

The FFM API has been stable since Java 22 under JEP 454. The examples in this article use current `MemorySegment`, `Arena`, and `ValueLayout` on JDK 22 and later, including Java 23 and JDK 27. `--enable-preview` is not needed; do not use old preview API names such as `MemorySession` or `ResourceScope`.

## 1. Three Layers of Protection of `MemorySegment`

A `MemorySegment` describes a contiguous memory region with an address, size, and scope. The API checks each access against the following properties:

| Property | Check Question | Exception on Violation |
| --- | --- | --- |
| Spatial bounds | Do the offset and value size lie within `byteSize()`? | `IndexOutOfBoundsException` |
| Temporal bounds | Is the segment's scope still alive? | `IllegalStateException` |
| Thread accessibility | Is the current thread permitted access by the scope? | `WrongThreadException` |
| Alignment | Does the address at offset satisfy the `ValueLayout` alignment? | `IllegalArgumentException` |

The first three layers are the focus of this article. Alignment is also checked independently; an offset can lie within bounds yet still be incompatible with the layout. For example, reading an `int` using `ValueLayout.JAVA_INT` at offset `1` is typically rejected because the layout requires 4-byte alignment.

`MemorySegment` can be a heap segment or a native segment:

- Heap segments are typically created with `MemorySegment.ofArray(...)` or `MemorySegment.ofBuffer(...)`. They can be accessed from any thread; their lifetime is tied to the backing object and managed automatically.
- Native segments are typically allocated through an `Arena`. The arena's scope determines when the memory is freed and which threads can access it.

## 2. Testing Out-of-Bounds Access

The offset of `MemorySegment.get(layout, offset)` and `set(layout, offset, value)` is measured in bytes. If a segment is 8 bytes long and reads an `int` (4 bytes), valid offsets are `0` or `4`. Offset `8` already lies just past the memory region; negative offsets are also invalid.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class BoundsCheckDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, Long.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 10);
            segment.set(ValueLayout.JAVA_INT, 4, 20);

            System.out.println(segment.get(ValueLayout.JAVA_INT, 0)); // 10
            System.out.println(segment.get(ValueLayout.JAVA_INT, 4)); // 20

            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, 8));
            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, -4));
        }
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Expected " + expected.getSimpleName()
                            + " but got " + actual,
                    actual);
        }
        throw new AssertionError(
                "Expected " + expected.getSimpleName() + " but no exception was thrown");
    }
}
```

The API checks the condition against the layout size: the offset must be non-negative and not greater than `segment.byteSize() - layout.byteSize()`. Checking via subtraction avoids overflow bugs that could occur if calculating `offset + layout.byteSize()` manually.

### Testing Smaller-Bounded Slices

`asSlice(offset, size)` creates a new segment sharing memory with the original segment, but with tighter spatial bounds. A slice cannot access beyond its own size, even when the corresponding address still lies inside the original segment.

The following snippet is the body of a test method and reuses the `expectThrows` helper declared in `BoundsCheckDemo`.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment whole = arena.allocate(32, Long.BYTES);
    MemorySegment slice = whole.asSlice(8, 4);

    slice.set(ValueLayout.JAVA_INT, 0, 123);
    System.out.println(slice.get(ValueLayout.JAVA_INT, 0)); // 123

    // The slice is only 4 bytes long, so offset 4 lacks room for an int.
    expectThrows(IndexOutOfBoundsException.class,
            () -> slice.get(ValueLayout.JAVA_INT, 4));
}
```

Slices inherit scope and thread access permissions from the original segment. Creating a slice does not extend lifetime and does not grant additional access permissions.

### Testing Indices and Size Multiplication

`getAtIndex(layout, index)` accepts a logical index instead of a byte offset. The actual offset is calculated as `index * layout.byteSize()`. If the index is negative, the multiplication overflows, or the data region exceeds the segment, the API throws `IndexOutOfBoundsException`.

The following snippet also reuses the `expectThrows` helper from the first example.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment ints = arena.allocate(4L * Integer.BYTES, Integer.BYTES);
    ints.setAtIndex(ValueLayout.JAVA_INT, 0, 11);
    ints.setAtIndex(ValueLayout.JAVA_INT, 1, 22);

    System.out.println(ints.getAtIndex(ValueLayout.JAVA_INT, 1)); // 22

    expectThrows(IndexOutOfBoundsException.class,
            () -> ints.getAtIndex(ValueLayout.JAVA_INT, 4));
    expectThrows(IndexOutOfBoundsException.class,
            () -> ints.getAtIndex(ValueLayout.JAVA_INT, -1));
    expectThrows(IndexOutOfBoundsException.class,
            () -> ints.getAtIndex(ValueLayout.JAVA_INT, Long.MAX_VALUE));
}
```

When processing untrusted input data, do not compute offsets manually by addition and hope the read will be valid. Validate offsets, element counts, and element sizes beforehand; still let `MemorySegment` perform the final check at the access operation.

## 3. Testing Use of a Segment After the `Arena` Closes

A native segment allocated by an arena has a finite lifetime. When the arena closes successfully, the scope transitions to a non-alive state and every segment linked to that scope becomes invalid. Reusing a segment after this point must throw `IllegalStateException`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class UseAfterCloseDemo {
    public static void main(String[] args) {
        MemorySegment escaped;

        try (Arena arena = Arena.ofConfined()) {
            escaped = arena.allocate(Integer.BYTES, Integer.BYTES);
            escaped.set(ValueLayout.JAVA_INT, 0, 42);

            if (!escaped.scope().isAlive()) {
                throw new AssertionError("Scope should still be alive");
            }
        } // arena closes here; native memory is freed

        if (escaped.scope().isAlive()) {
            throw new AssertionError("Scope should be invalidated after close");
        }

        expectThrows(IllegalStateException.class,
                () -> escaped.get(ValueLayout.JAVA_INT, 0));
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError("Unexpected exception: " + actual, actual);
        }
        throw new AssertionError("Expected " + expected.getSimpleName());
    }
}
```

`try-with-resources` guarantees `arena.close()` is called upon exiting the block, even if the block body throws an exception. The example intentionally keeps the `escaped` reference outside the block solely to test use-after-close. In application code, keep segment usage inside the block owning the arena and do not return native segments outside if their lifetime is not clearly communicated.

`scope().isAlive()` is useful for observing lifetime in diagnostics and testing. Do not use a single `isAlive()` check as a substitute for lifetime management: another thread could close a shared arena after the check but before the subsequent access. Read/write operations must still sit within an explicit arena ownership and closing protocol.

### Closing an Arena Twice

Explicit close is not an idempotent operation. Calling `close()` a second time on an already-closed confined/shared arena throws `IllegalStateException`. This behavior helps catch ownership-management bugs instead of silently hiding repeated closes.

```java
import java.lang.foreign.Arena;

public class DoubleCloseDemo {
    public static void main(String[] args) {
        Arena arena = Arena.ofConfined();
        arena.close();

        try {
            arena.close();
            throw new AssertionError("Second close should fail");
        } catch (IllegalStateException expected) {
            System.out.println("Second close was rejected");
        }
    }
}
```

Do not use the double-close example as a regular resource-management pattern. Each arena has one owner responsible for closing it exactly once; `try-with-resources` is the straightforward way to express that rule.

## 4. Testing Accessing a Native Segment from the Wrong Thread

`Arena.ofConfined()` binds the arena to the thread that created it. Native segments allocated from this arena can be accessed only by the owner thread. Another thread calling `get`, `set`, or restricted segment operations will receive `WrongThreadException`.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

public class WrongThreadAccessDemo {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(
                    Integer.BYTES, Integer.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 7);

            AtomicReference<RuntimeException> failure = new AtomicReference<>();
            Thread worker = new Thread(() -> {
                try {
                    segment.get(ValueLayout.JAVA_INT, 0);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            }, "non-owner");

            if (segment.isAccessibleBy(worker)) {
                throw new AssertionError("Confined segment must reject worker thread");
            }

            worker.start();
            worker.join();

            if (!(failure.get() instanceof WrongThreadException)) {
                throw new AssertionError(
                        "Expected WrongThreadException but got " + failure.get());
            }
        }
    }
}
```

`WrongThreadException` is a runtime exception in `java.lang`. It differs from `IllegalStateException` used for expired scopes and differs from `IndexOutOfBoundsException` used for out-of-bounds offsets.

Access permissions can be pre-checked with `segment.isAccessibleBy(thread)`. This method is helpful for diagnostics and writing assertions; it does not replace checking at the actual access operation. Do not design programs by checking once and assuming access will remain intact forever, especially when a scope could be closed from another thread.

### Closing a Confined Arena from the Wrong Thread

The confinement rule also applies to `Arena.close()`. A non-owner thread calling `close()` on a confined arena receives `WrongThreadException`; the arena remains open for the owner thread to close later.

```java
try (Arena arena = Arena.ofConfined()) {
    AtomicReference<RuntimeException> failure = new AtomicReference<>();

    Thread closer = new Thread(() -> {
        try {
            arena.close();
        } catch (RuntimeException ex) {
            failure.set(ex);
        }
    });

    closer.start();
    closer.join();

    if (!(failure.get() instanceof WrongThreadException)) {
        throw new AssertionError("Expected WrongThreadException");
    }

    if (!arena.scope().isAlive()) {
        throw new AssertionError("Wrong-thread close must not close the arena");
    }
} // owner thread closes arena here
```

## 5. Distinguishing Confined, Shared, and Heap Segments

Not every segment is confined to one thread. Access rights depend on the segment's creation source and scope:

| Segment/Arena Type | Lifetime | Accessible Threads | Explicitly Closeable |
| --- | --- | --- | --- |
| Native segment from `Arena.ofConfined()` | From creation until owner closes | Owner thread only | Yes, owner thread only |
| Native segment from `Arena.ofShared()` | From creation until close | Any thread | Yes, any thread |
| Segment from `Arena.ofAuto()` | Managed by GC | Any thread | No; `close()` throws `UnsupportedOperationException` |
| Segment from `Arena.global()` | Unbounded | Any thread | No; memory is not freed |
| Heap segment from `MemorySegment.ofArray(...)` | By backing array and automatic scope | Any thread | Not manually closed |

Example of a heap segment being read from another thread:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

int[] values = { 100 };
MemorySegment heapSegment = MemorySegment.ofArray(values);
AtomicReference<Throwable> failure = new AtomicReference<>();

Thread worker = new Thread(() -> {
    try {
        int value = heapSegment.getAtIndex(ValueLayout.JAVA_INT, 0);
        if (value != 100) {
            throw new AssertionError("Unexpected value: " + value);
        }
    } catch (Throwable ex) {
        failure.set(ex);
    }
});

worker.start();
worker.join();

if (failure.get() != null) {
    throw new AssertionError("Heap segment access failed", failure.get());
}
```

A heap segment can be accessed from multiple threads, but that does **not** make updates atomic. If multiple threads write the same value concurrently, `VarHandle`, atomic classes, locks, or an appropriate synchronization protocol are still required. `Arena.ofShared()` likewise only permits access from multiple threads; it does not synchronize data automatically.

## 6. Testing Valid Access with a Shared Arena

If multiple threads truly need to use a native segment, create the segment from `Arena.ofShared()`. The following example verifies a worker thread can write data and the owner reads it back after `join()`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

public class SharedArenaAccessDemo {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment segment = arena.allocate(
                    Integer.BYTES, Integer.BYTES);
            AtomicReference<RuntimeException> failure = new AtomicReference<>();

            Thread worker = new Thread(() -> {
                try {
                    segment.set(ValueLayout.JAVA_INT, 0, 99);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            });

            worker.start();
            worker.join();

            if (failure.get() != null) {
                throw new AssertionError("Worker access failed", failure.get());
            }

            System.out.println(segment.get(ValueLayout.JAVA_INT, 0)); // 99
        } // Close arena only after worker has finished
    }
}
```

`Thread.join()` guarantees the worker finishes before the current thread reads back and closes the arena. With executors or virtual threads, you must also wait for tasks to finish before closing the arena. Do not let workers continue accessing a native segment after the owner has closed the scope.

## 7. Combined Test Suite

Assertions can be grouped into a small program to verify the three main error categories and two permitted multithreaded access cases:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.atomic.AtomicReference;

public class MemorySegmentSafetyChecks {
    public static void main(String[] args) throws InterruptedException {
        testBounds();
        testUseAfterClose();
        testWrongThread();
        testSharedArena();
        testHeapSegmentFromAnotherThread();
        System.out.println("All MemorySegment safety checks passed.");
    }

    static void testBounds() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, Long.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 1);
            segment.set(ValueLayout.JAVA_INT, 4, 2);

            check(segment.get(ValueLayout.JAVA_INT, 4) == 2,
                    "Last valid int offset should be readable");
            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, 8));
            expectThrows(IndexOutOfBoundsException.class,
                    () -> segment.get(ValueLayout.JAVA_INT, -4));

            MemorySegment slice = segment.asSlice(4, 4);
            expectThrows(IndexOutOfBoundsException.class,
                    () -> slice.get(ValueLayout.JAVA_INT, 4));
        }
    }

    static void testUseAfterClose() {
        MemorySegment segment;
        try (Arena arena = Arena.ofConfined()) {
            segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            segment.set(ValueLayout.JAVA_INT, 0, 42);
        }

        check(!segment.scope().isAlive(), "Closed scope must not be alive");
        expectThrows(IllegalStateException.class,
                () -> segment.get(ValueLayout.JAVA_INT, 0));
    }

    static void testWrongThread() throws InterruptedException {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            AtomicReference<RuntimeException> failure = new AtomicReference<>();

            Thread worker = new Thread(() -> {
                try {
                    segment.get(ValueLayout.JAVA_INT, 0);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            });

            check(!segment.isAccessibleBy(worker),
                    "Confined segment must reject another thread");
            worker.start();
            worker.join();

            check(failure.get() instanceof WrongThreadException,
                    "Expected WrongThreadException, got " + failure.get());
        }
    }

    static void testSharedArena() throws InterruptedException {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            AtomicReference<RuntimeException> failure = new AtomicReference<>();

            Thread worker = new Thread(() -> {
                try {
                    segment.set(ValueLayout.JAVA_INT, 0, 99);
                } catch (RuntimeException ex) {
                    failure.set(ex);
                }
            });

            worker.start();
            worker.join();

            check(failure.get() == null, "Shared arena access failed: " + failure.get());
            check(segment.get(ValueLayout.JAVA_INT, 0) == 99,
                    "Shared arena value was not visible after join");
        }
    }

    static void testHeapSegmentFromAnotherThread() throws InterruptedException {
        MemorySegment segment = MemorySegment.ofArray(new int[] { 123 });
        AtomicReference<Throwable> failure = new AtomicReference<>();

        Thread worker = new Thread(() -> {
            try {
                check(segment.getAtIndex(ValueLayout.JAVA_INT, 0) == 123,
                        "Unexpected heap segment value");
            } catch (Throwable ex) {
                failure.set(ex);
            }
        });

        worker.start();
        worker.join();
        check(failure.get() == null, "Heap segment access failed: " + failure.get());
    }

    static void expectThrows(
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Expected " + expected.getSimpleName() + " but got " + actual,
                    actual);
        }
        throw new AssertionError(
                "Expected " + expected.getSimpleName() + " but no exception was thrown");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run on JDK 22 and later:

```bash
javac MemorySegmentSafetyChecks.java
java MemorySegmentSafetyChecks
```

Expected output:

```text
All MemorySegment safety checks passed.
```

The program tests the last valid offset, negative/out-of-bounds offsets, smaller-bounded slices, use after close, accessing a native segment from the wrong thread, and two permitted multithreaded access cases. This is an API/lifetime test, not a performance benchmark.

## 8. Exception Table and How to Read Errors

| Exception | Cause | Resolution |
| --- | --- | --- |
| `IndexOutOfBoundsException` | Negative offset, out-of-range offset, overflow in index times size, slice too short | Check `byteSize`, offset, and layout size; use `asSlice` to create clear narrower bounds |
| `IllegalStateException` | Scope closed or no longer alive; also occurs if arena is already closed | Identify owner and lifetime; do not use segment after scope expires |
| `WrongThreadException` | Confined arena's native segment accessed or arena closed from a non-owner thread | Move operations to owner thread or use shared arena if sharing is needed |
| `IllegalArgumentException` | Offset fails layout alignment; incompatible layout; write operation on read-only segment | Choose the right layout, check alignment, and check read-only state |
| `UnsupportedOperationException` | Attempting to close an arena not supporting explicit close such as `ofAuto()` or `global()` | Choose an arena with an appropriate lifetime; do not call close on non-closeable arenas |

Do not catch all exceptions broadly and proceed as if the operation succeeded. The three core errors denote three distinct causes: wrong bounds, wrong lifetime, and wrong thread. Handling them by cause helps catch design mistakes earlier.

## 9. Design Principles to Avoid Bugs in Applications

1. **Keep segments within the arena's lifetime:** prefer passing copied data out of scope; if a segment must be passed, also pass the lifetime and access-permission contract.
2. **Close on the right thread:** a confined arena is created, used, and closed by the owner thread. Do not delegate closing the arena to a callback running on another thread pool.
3. **Choose shared arenas intentionally:** use them when multiple threads need access to native memory; shared does not replace locks or atomic updates.
4. **Wait for workers to finish before closing:** keep the arena alive until all tasks using the segment have completed. With executors, shut down the executor or await futures before closing the arena.
5. **Use slices to narrow access permissions:** give each component a slice containing only the data region it needs. Slices inherit the lifetime and thread policy of the parent segment.
6. **Verify sizes against layouts:** compute byte counts as element size times count with overflow checks; avoid adding offsets and sizes in ways that can overflow `long`.
7. **Use `isAlive()` and `isAccessibleBy()` for diagnostics:** these methods help write assertions and logs, while actual access operations must still be guarded by real lifetime/ownership.
8. **Do not rely on `Arena.ofAuto()` for timely deallocation:** automatic arenas are managed by GC and cannot be closed explicitly. For native resources needing deterministic release, prefer confined or shared arenas with `try-with-resources`.

Heap segments from `MemorySegment.ofArray(...)` do not suffer confinement errors like native segments from confined arenas, yet the backing array can still be modified concurrently. Bounds/lifetime checks do not replace application data synchronization.

## 10. Version Status and References

| Component | Status |
| --- | --- |
| Foreign Function & Memory API | Official since Java 22 under JEP 454 |
| `MemorySegment`, `Arena`, `ValueLayout` | Stable API in `java.base`, no preview required |
| `Arena.ofConfined()` and `Arena.ofShared()` | Standard API for managing lifetime and thread access permissions |
| `WrongThreadException` | Standard runtime exception since Java 19 |

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — finalizes FFM API in JDK 22.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — spatial bounds, temporal bounds, slicing, access operations, and exceptions.
- [MemorySegment.Scope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.Scope.html) — lifetime and `isAlive()`.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — confined/shared/automatic/global arenas, close, and thread-confinement.
- [WrongThreadException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/WrongThreadException.html) — exception when an operation is invoked from a disallowed thread.
- [Core Libraries Developer Guide: Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html) — guide to using segments, arenas, and lifetimes.

When testing FFM, craft each scenario separately to verify the exact exception: bounds error while scope is alive and on the right thread; use-after-close error when called from the right thread after scope closure; wrong-thread error while scope is alive but accessed from a disallowed thread. Separating these three conditions keeps tests deterministic and pinpoints the exact memory-safety contract the program is violating.
