# Verifying VarHandle, Arena, and Memory Access Bounds

This exercise combines `VarHandle` with the Foreign Function and Memory API (FFM) to read, write, and update a native memory region in a controlled manner. You will create a `VarHandle` for an `int` lane, allocate a `MemorySegment` with proper alignment, compare plain, acquire/release, volatile, and atomic access modes, and verify thread confinement, bounds, and lifetime enforcement managed by `Arena`.

The goal is to observe the guarantees the API actually provides. `Arena.ofShared()` allows multiple threads to access the same segment, but does not automatically synchronize reads and writes. `VarHandle.getAndAdd()` performs an atomic update, whereas a `setRelease()`/`getAcquire()` pair publishes data with memory-ordering guarantees. Alignment, bounds, and lifetime are independent conditions; an access succeeds only when all are satisfied.

**API Versions:** `VarHandle` has been an official API since Java 9. The FFM API, including `MemorySegment`, `Arena`, and `ValueLayout`, became an official API in Java 22 under JEP 454. This exercise uses stable APIs on JDK 27 without `--enable-preview` and without old incubator FFM API names.

## 1. Learning Outcomes

After completing this exercise, you will be able to:

1. Create a `VarHandle` from `ValueLayout.JAVA_INT` and access a segment using `(MemorySegment, long)` coordinates.
2. Allocate 4-byte aligned native memory and verify accesses at valid offsets.
3. Distinguish plain, acquire, release, volatile, and atomic read-modify-write modes.
4. Choose `Arena.ofConfined()` for owner-thread-only memory and `Arena.ofShared()` for shared memory.
5. Recognize `WrongThreadException`, `IllegalStateException`, `IndexOutOfBoundsException`, and `UnsupportedOperationException` in concrete scenarios.
6. Avoid data races, out-of-bounds accesses, and use-after-close bugs on segments.

## 2. Background Concepts

### MemorySegment and ValueLayout

`MemorySegment` represents a contiguous region of memory, either on the Java heap or off-heap. A segment enforces three critical constraints:

- **Spatial bounds:** every access must fall completely within the segment's memory range.
- **Temporal bounds:** the segment's scope must still be alive; once its arena closes, segments allocated from that arena are no longer accessible.
- **Thread confinement:** a native segment may be accessed only from threads permitted by its arena.

`ValueLayout.JAVA_INT` describes a Java `int` value with a size of 4 bytes and a natural alignment of 4 bytes. `Arena.allocate(8, 4)` allocates an 8-byte native segment whose starting address is aligned to a multiple of 4. Therefore, offsets `0` and `4` are valid for `JAVA_INT`; offset `1` is not.

### Creating a VarHandle for MemorySegment

```java
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

static final VarHandle INT = ValueLayout.JAVA_INT.varHandle();
```

This VarHandle has variable type `int` and two coordinates `(MemorySegment, long)`. The `long` coordinate is the byte offset from the start of the segment:

```java
INT.set(segment, 0L, 42);
int value = (int) INT.get(segment, 0L);
```

A VarHandle created from a layout checks alignment according to that layout. For `JAVA_INT`, every accessed address must satisfy 4-byte alignment. Atomic accesses are only guaranteed at aligned addresses.

### Arena and Native Memory Lifetimes

| Arena | Threads permitted to access segment | Lifetime | Explicitly closeable |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Only the owner thread that created the arena | From creation until `close()` | Yes, by owner thread |
| `Arena.ofShared()` | Any thread | From creation until `close()` | Yes, by any thread |
| `Arena.ofAuto()` | Any thread | Managed by garbage collector | No |
| `Arena.global()` | Any thread | Unbounded | No |

This exercise uses confined and shared arenas to test two common scenarios. `ofAuto()` and global arenas are unsuitable when you need to explicitly test the moment memory is released.

## 3. Comparing Access Modes

VarHandle offers multiple access modes differing in memory ordering and atomicity:

| Group | Methods | Key guarantee | When to use |
| --- | --- | --- | --- |
| Plain | `get()`, `set()` | Establishes no ordering observed across threads. For `int`, a single plain read/write is bitwise atomic, with no visibility/happens-before guarantee | Single-threaded access or data already synchronized by another mechanism |
| Acquire/Release | `getAcquire()`, `setRelease()` | Release orders prior operations before the write; acquire orders subsequent operations after the read. A matching pair can publish data | Producer writes payload then publishes a flag; consumer waits for flag then reads payload |
| Volatile | `getVolatile()`, `setVolatile()` | Has memory semantics of reading/writing a `volatile` variable; volatile accesses are totally ordered | When volatile visibility and stronger total ordering than acquire/release are needed |
| Atomic update | `compareAndSet()`, `getAndAdd()` | Read-modify-write update executes as one atomic operation; no lost updates from interleaved threads | Counters, status flags, and shared value updates |

Plain `get()`/`set()` on an `int` does not make `get() + 1` followed by `set()` atomic. Two threads can read the same value and overwrite each other's result. Use `getAndAdd()` or `compareAndSet()` for read-modify-write operations.

`getAcquire()`/`setRelease()` do not replace atomic updates either. They establish memory ordering for a publish/observe pair; if multiple threads update a shared counter concurrently, you need an atomic operation or a lock.

## 4. Creating the Project and Running the Exercise

Create `VarHandleArenaLab.java` with the code in the next section. Compile using JDK 27, targeting `--release 22` to prove the exercise requires only official FFM APIs available since Java 22:

```shell
mkdir out
javac --release 22 -d out VarHandleArenaLab.java
java -cp out VarHandleArenaLab
```

You may replace `--release 22` with `--release 27` if the project directly targets JDK 27. Do not add `--enable-preview`: all APIs used in this exercise are stable.

## 5. Complete Practice Program

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;
import java.lang.WrongThreadException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class VarHandleArenaLab {

    // JAVA_INT has a 4-byte size and 4-byte alignment.
    private static final VarHandle INT = ValueLayout.JAVA_INT.varHandle();

    public static void main(String[] args) throws Exception {
        checkAlignedAccessAndBounds();
        checkConfinedArena();
        checkClosedSegment();
        checkReleaseAcquirePublication();
        checkAtomicUpdates();

        System.out.println("ALL CHECKS PASSED");
    }

    private static void checkAlignedAccessAndBounds() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, Integer.BYTES);

            check(segment.byteSize() == 8, "segment size must be 8 bytes");
            check(ValueLayout.JAVA_INT.byteAlignment() == Integer.BYTES,
                    "JAVA_INT alignment must be 4 bytes");
            check(INT.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD),
                    "aligned int handle must support getAndAdd");

            // Two int lanes at offsets 0 and 4.
            INT.set(segment, 0L, 10);
            INT.set(segment, 4L, 20);

            check((int) INT.get(segment, 0L) == 10, "first lane mismatch");
            check((int) INT.get(segment, 4L) == 20, "second lane mismatch");
            System.out.println("aligned plain access: PASS");

            // JAVA_INT requires access addresses divisible by 4.
            expect(IllegalStateException.class,
                    () -> { INT.get(segment, 1L); },
                    "misaligned offset");

            // Segment is 8 bytes long; an int at offset 8 is out of bounds.
            expect(IndexOutOfBoundsException.class,
                    () -> { INT.get(segment, 8L); },
                    "out-of-bounds offset");

            // Unaligned layout supports get/set only, not atomic updates.
            VarHandle unalignedInt = ValueLayout.JAVA_INT_UNALIGNED.varHandle();
            check(!unalignedInt.isAccessModeSupported(
                            VarHandle.AccessMode.GET_AND_ADD),
                    "unaligned int handle must not support getAndAdd");
            expect(UnsupportedOperationException.class,
                    () -> { unalignedInt.getAndAdd(segment, 0L, 1); },
                    "unaligned atomic update");
        }
    }

    private static void checkConfinedArena() throws Exception {
        // Executor is created outside the arena so the arena stays alive while the task runs.
        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
                INT.set(segment, 0L, 7);

                Future<Integer> future = executor.submit(
                        () -> (int) INT.get(segment, 0L));

                try {
                    future.get(5, TimeUnit.SECONDS);
                    throw new AssertionError("expected WrongThreadException");
                } catch (ExecutionException exception) {
                    if (!(exception.getCause() instanceof WrongThreadException)) {
                        throw new AssertionError(
                                "unexpected worker exception", exception.getCause());
                    }
                    System.out.println(
                            "confined cross-thread access: WrongThreadException");
                }
            }
        }
    }

    private static void checkClosedSegment() {
        MemorySegment closedSegment = allocateThenClose();

        // The arena is already closed when allocateThenClose() returns.
        expect(IllegalStateException.class,
                () -> { INT.get(closedSegment, 0L); },
                "closed segment access");
    }

    private static MemorySegment allocateThenClose() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(Integer.BYTES, Integer.BYTES);
            INT.set(segment, 0L, 99);
            return segment;
        }
    }

    private static void checkReleaseAcquirePublication() throws Exception {
        try (Arena arena = Arena.ofShared();
             ExecutorService executor = Executors.newFixedThreadPool(2)) {

            // Offset 0: payload; offset 4: ready flag.
            MemorySegment segment = arena.allocate(8, Integer.BYTES);

            Future<Integer> reader = executor.submit(() -> {
                long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);

                while ((int) INT.getAcquire(segment, 4L) == 0) {
                    if (System.nanoTime() >= deadline) {
                        throw new AssertionError("publication timed out");
                    }
                    Thread.onSpinWait();
                }

                // Once acquire sees ready=1, the payload published before release is visible.
                return (int) INT.get(segment, 0L);
            });

            Future<?> writer = executor.submit(() -> {
                INT.set(segment, 0L, 42);       // plain write payload
                INT.setRelease(segment, 4L, 1); // publish payload
            });

            writer.get(5, TimeUnit.SECONDS);
            int observed = reader.get(6, TimeUnit.SECONDS);
            check(observed == 42, "acquire reader did not observe payload");
            System.out.println("release/acquire publication: PASS (42)");

            // Volatile accesses have a total order relative to other volatile accesses.
            INT.setVolatile(segment, 4L, 2);
            check((int) INT.getVolatile(segment, 4L) == 2,
                    "volatile flag mismatch");
            System.out.println("volatile read/write: PASS");
        }
    }

    private static void checkAtomicUpdates() throws Exception {
        final int workers = 4;
        final int incrementsPerWorker = 10_000;

        try (Arena arena = Arena.ofShared();
             ExecutorService executor = Executors.newFixedThreadPool(workers)) {

            MemorySegment counter = arena.allocate(Integer.BYTES, Integer.BYTES);
            INT.set(counter, 0L, 0);

            List<Future<?>> tasks = new ArrayList<>();
            for (int worker = 0; worker < workers; worker++) {
                tasks.add(executor.submit(() -> {
                    for (int i = 0; i < incrementsPerWorker; i++) {
                        INT.getAndAdd(counter, 0L, 1);
                    }
                }));
            }

            for (Future<?> task : tasks) {
                task.get(10, TimeUnit.SECONDS);
            }

            int expected = workers * incrementsPerWorker;
            int actual = (int) INT.getVolatile(counter, 0L);
            check(actual == expected,
                    "atomic counter mismatch: expected " + expected + ", got " + actual);
            System.out.println("atomic getAndAdd: PASS (" + actual + ")");

            boolean changed = INT.compareAndSet(counter, 0L, expected, expected + 1);
            check(changed, "compareAndSet should replace the expected value");
            check((int) INT.getVolatile(counter, 0L) == expected + 1,
                    "compareAndSet result mismatch");
            System.out.println("compareAndSet: PASS");
        }
    }

    private static void expect(
            Class<? extends Throwable> expected,
            Runnable action,
            String label) {
        try {
            action.run();
        } catch (Throwable actual) {
            if (expected.isInstance(actual)) {
                System.out.println(label + ": " + actual.getClass().getSimpleName());
                return;
            }
            throw new AssertionError(
                    label + ": expected " + expected.getSimpleName()
                            + ", got " + actual.getClass().getSimpleName(),
                    actual);
        }
        throw new AssertionError(
                label + ": expected " + expected.getSimpleName() + " but no exception was thrown");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

## 6. Running and Verifying Output

When successful, the output looks like:

```text
aligned plain access: PASS
misaligned offset: IllegalStateException
out-of-bounds offset: IndexOutOfBoundsException
unaligned atomic update: UnsupportedOperationException
confined cross-thread access: WrongThreadException
closed segment access: IllegalStateException
release/acquire publication: PASS (42)
volatile read/write: PASS
atomic getAndAdd: PASS (40000)
compareAndSet: PASS
ALL CHECKS PASSED
```

If an assertion fails, the program terminates with `AssertionError`. If a different exception occurs at a checked call, the `expect()` helper reports the wrong exception type rather than accepting it as valid.

### Explaining Each Result

| Check | Expected result | What is verified |
| --- | --- | --- |
| Plain access at offsets 0 and 4 | Reads back 10 and 20 | VarHandle coordinates and byte offsets are valid |
| Offset 1 with `JAVA_INT` | `IllegalStateException` | Access address is not aligned to 4-byte alignment |
| Offset 8 in an 8-byte segment | `IndexOutOfBoundsException` | 4-byte access does not fit within segment bounds |
| `getAndAdd` via `JAVA_INT_UNALIGNED` | `UnsupportedOperationException` | Unaligned handle supports only plain `get`/`set` |
| Access confined segment from executor thread | `WrongThreadException` | Arena confines segment access to owner thread |
| Access after `Arena.close()` | `IllegalStateException` | Scope is no longer alive and native memory was released |
| Release/acquire | Reader observes payload `42` | Acquire sees release flag and observes operations prior to release |
| Atomic counter | `40000` | No lost updates when multiple threads call `getAndAdd` |
| Compare-and-set | Value increments by one | Update succeeds only if current value equals expected value |

## 7. Analyzing Alignment and Atomic Modes

A VarHandle derived from a memory layout has three key properties:

- Carrier type `T`: the Java type read/written by the handle, here `int`.
- Alignment constraint `A`: `ValueLayout.JAVA_INT.byteAlignment()`, which equals 4.
- Access size `S`: `ValueLayout.JAVA_INT.byteSize()`, which equals 4.

A handle is considered aligned when `A >= S` and the physical address of the access also satisfies the alignment. For `JAVA_INT`, `A = S = 4`; `arena.allocate(8, 4)` guarantees a base address divisible by 4, while valid offsets must be multiples of 4.

| Layout/address | Plain get/set | Acquire/release/volatile | Atomic update |
| --- | --- | --- | --- |
| `JAVA_INT`, 4-byte aligned address | Supported | Supported | Supported for `int` |
| `JAVA_INT`, unaligned offset | Access fails with `IllegalStateException` | Access fails | Access fails |
| `JAVA_INT_UNALIGNED` (alignment 1, size 4) | Supported, but may word-tear | Not supported | Not supported; throws `UnsupportedOperationException` |

Do not lower a layout's alignment to 1 merely to bypass offset errors. Unaligned accesses can hurt performance/portability and do not provide atomic updates. If a native data structure expects an aligned `int`, fix the layout or offset to represent that structure accurately.

## 8. Plain, Acquire/Release, Volatile, and Atomic in Practice

### Plain get/set

```java
INT.set(segment, 0L, 5);
int value = (int) INT.get(segment, 0L);
```

Plain mode establishes no happens-before relationship across threads. For `int`, an individual `get` or `set` is bitwise atomic, but that does not guarantee another thread sees the new value in time. An increment consisting of `get` followed by `set` can still lose updates.

### Release/Acquire for Publishing Data

The producer writes the payload first, then uses `setRelease()` to publish the flag. The consumer loops on `getAcquire()` until it observes the published flag, then reads the payload. When acquire reads the value written by release, operations prior to release are ordered before operations following acquire.

Acquire/release fits simple publish/consume patterns. If multiple producers modify the payload concurrently, you need ownership rules, locks, or an appropriate atomic protocol. A single release/acquire pair does not solve every race condition.

### Volatile

`setVolatile()` and `getVolatile()` have semantics like operations on a `volatile` variable. Volatile accesses are totally ordered with respect to one another. This is stronger than acquire/release for certain protocols, though it still does not turn a multi-step sequence into an atomic transaction.

### Atomic Updates

`getAndAdd()` performs read, addition, and write as a single atomic operation. `compareAndSet()` writes the new value only if the current value equals the expected value. These operations resolve concurrent updates on a single location; they do not automatically protect invariants spanning multiple fields.

Do not mix plain accesses with volatile/atomic accesses on the same shared location without an explicit memory-ordering design. The VarHandle documentation warns that mixing access modes can produce outcomes difficult to reason about under the Java Memory Model.

## 9. Confined and Shared Arenas: Choosing by Ownership

### When to Use Confined

Choose `Arena.ofConfined()` when a single thread creates, uses, and closes the segment. This is a good default for sequential processing or short-lived native operations:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(64, 8);
    // Only the owner thread accesses the segment here.
}
```

If another thread accesses the segment or attempts to close the confined arena, the API throws `WrongThreadException`. Do not pass a confined segment to an executor or callback running on a different thread.

### When to Use Shared

Choose `Arena.ofShared()` when multiple threads must access the same segment. A shared arena has no single owner thread and may be closed by any thread:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(64, 8);
    // Can pass the segment to worker threads.
    // Use VarHandle/locks to synchronize contents if workers access the same region.
}
```

Shared only removes the thread-confinement restriction. It does not provide mutual exclusion, does not establish happens-before for plain accesses, and does not prevent data races. When multiple workers read/write a region, choose appropriate access modes or partition the segment into non-overlapping slices.

### Closing the Arena After Workers Finish

A finite-lifetime arena must be closed after all operations using its segments have finished. In the sample program, `ExecutorService` is declared after `Arena` in try-with-resources, so the executor closes before the arena. Calling `Future.get()` also ensures tasks finish before leaving the block.

Do not close an arena while another thread is still accessing its segments. Do not retain a `MemorySegment` in caches or objects that outlive its owning arena. Once an arena closes, every segment in that scope becomes invalid; subsequent accesses throw `IllegalStateException`.

## 10. Common Errors and Troubleshooting

| Exception | Cause in this exercise | Resolution |
| --- | --- | --- |
| `WrongThreadException` | Non-owner thread accesses confined segment or closes confined arena | Use the segment on the owner thread or switch to a shared arena when sharing is truly needed |
| `IllegalStateException` | Accessing a closed segment; or misaligned VarHandle access | Check lifetime and verify `segment.address() + offset` against layout alignment |
| `IndexOutOfBoundsException` | Access offset/size exceeds spatial bounds | Verify `offset >= 0` and `offset <= segment.byteSize() - layout.byteSize()` |
| `UnsupportedOperationException` | Access mode unsupported by handle, e.g., atomic update on unaligned handle | Use an aligned layout and aligned access address |
| `IllegalArgumentException` | Invalid layout or allocation arguments; direct MemorySegment access with incompatible alignment | Check layout, byte alignment, and allocation size |

Note that `MemorySegment.get(ValueLayout, offset)` and VarHandle memory access are two distinct call paths. Direct segment access throws `IllegalArgumentException` when layout alignment is incompatible; a misaligned VarHandle memory access throws `IllegalStateException`. Identify which access form is being used when diagnosing errors.

## 11. Extension Exercises

1. **Replace `int` with `long`:** create `ValueLayout.JAVA_LONG.varHandle()`, allocate 16 bytes with 8-byte alignment, and verify offsets `0` and `8` work. Verify atomic `getAndAdd` is supported on the aligned long handle.
2. **Compare unaligned layouts:** use `JAVA_LONG_UNALIGNED` and verify `GET_AND_ADD` is unsupported. Explain why unaligned `get`/`set` is insufficient for a thread-safe counter.
3. **Compare acquire/release vs. volatile:** rewrite the publication example using `setVolatile`/`getVolatile`, keeping the payload and flag. Explain the difference in ordering guarantees.
4. **Use a compare-and-set loop:** write a counter increment using `compareAndSet` instead of `getAndAdd`; count retries under multiple workers.
5. **Partition slices:** allocate a large segment in a shared arena, create non-overlapping slices per worker, and use plain access on each worker's own slice. Explain why having no two workers write to the same address prevents write-write races on those lanes.
6. **Test close ownership:** try closing a confined arena from a worker thread and confirm `WrongThreadException`; then close it on the owner thread and confirm the segment becomes invalid.

## 12. Completion Checklist

- [ ] Use `ValueLayout.JAVA_INT.varHandle()` with `(MemorySegment, long)` coordinates.
- [ ] Allocate a segment with `Arena.allocate(8, 4)` and access offsets 0 and 4.
- [ ] Observe the alignment error at offset 1 and bounds error at offset 8.
- [ ] Verify the unaligned handle does not support `GET_AND_ADD`.
- [ ] Use plain access in the single-threaded case.
- [ ] Use `setRelease()`/`getAcquire()` to publish a payload.
- [ ] Compare `setVolatile()`/`getVolatile()`.
- [ ] Use `getAndAdd()` and `compareAndSet()` for atomic updates.
- [ ] Use a confined arena and confirm cross-thread access throws `WrongThreadException`.
- [ ] Use a shared arena for worker threads and wait for all workers to complete before closing.
- [ ] Access the segment after closing the arena and confirm `IllegalStateException`.
- [ ] Ensure no plain data races occur on locations accessed by multiple threads.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API became an official feature in Java 22.
- [Arena (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — allocation, confined/shared arenas, thread ownership, and close semantics.
- [MemorySegment (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — spatial bounds, temporal bounds, alignment, and VarHandle access.
- [ValueLayout (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — sizes, alignment, `JAVA_INT`, `JAVA_INT_UNALIGNED`, and `varHandle()`.
- [MemoryLayout (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — layout paths and access modes supported by aligned/unaligned VarHandles.
- [VarHandle (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — plain, acquire/release, volatile, compare-and-set, and atomic update modes; API available since Java 9.
- [WrongThreadException (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/WrongThreadException.html) — exception signaling an operation was called from a disallowed thread.
- [Memory Segments and Arenas (Java SE 27 Guide)](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html) — guide to segment lifetimes, confined/shared arenas, and native memory access.
- [Memory Layouts and Structured Access (Java SE 27 Guide)](https://docs.oracle.com/en/java/javase/27/core/memory-layouts-and-structured-access.html) — using layouts and VarHandles for structured data.
