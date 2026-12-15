# `MemorySegment` and `Arena` of FFM Finalized in Java 22

The Foreign Function & Memory API (FFM) enables Java to access off-heap memory regions and interact with data or functions outside the JVM. The two core concepts on the memory access side are **`MemorySegment`**, describing a bounded contiguous memory region, and **`Arena`**, managing the lifecycle of allocated native memory.

The FFM API became an official API in **Java 22 under JEP 454**. On Java 22 and later, use the `java.lang.foreign` package; no preview flag is needed. This article focuses on the current stable API, how to choose an Arena, safe data reading/writing, layouts, slicing, and important limitations when working with native memory.

## 1. Status Across Java Versions

| Version | JEP | Status |
| --- | --- | --- |
| Java 19 | JEP 424 | Incubator API. |
| Java 20 | JEP 434 | Second Incubator API. |
| Java 21 | JEP 442 | Third Preview. |
| Java 22 | JEP 454 | Final FFM API, no longer preview. |
| Java 23 and later | `java.lang.foreign` | Use standard API; `--enable-preview` not needed. |

When reading legacy code, you may encounter the `jdk.incubator.foreign` package along with names like `ResourceScope`, `MemoryAddress`, `MemoryAccess`, or `CLinker`. These are names from incubator/preview stages before the API was finalized. New code should use `MemorySegment`, `Arena`, `Linker`, `AddressLayout`, and the types in `java.lang.foreign`.

## 2. What Is `MemorySegment`?

`MemorySegment` describes a contiguous memory region with an address, size, and scope. A segment can represent data located on the Java heap or off-heap:

| Segment Type | Where Data Resides | Common Creation | Lifecycle |
| --- | --- | --- | --- |
| Heap segment | On the Java heap | `MemorySegment.ofArray(...)` | Tied to the array's memory; managed by GC. |
| Native segment | Outside the Java heap | `arena.allocate(...)` | Controlled by the Arena; depends on the Arena's scope. |
| Mapped segment | File region mapped into memory | `FileChannel.map(..., arena)` | Scope tied to the Arena used when mapping. |

Example creating a heap segment from an `int` array:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

int[] values = {10, 20, 30, 40};
MemorySegment segment = MemorySegment.ofArray(values);

int third = segment.getAtIndex(ValueLayout.JAVA_INT, 2);
segment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

System.out.println(third);    // 30
System.out.println(values[1]); // 99
```

A heap segment directly accesses the backing array's memory. Changes through the segment are reflected in the array and vice versa. Heap segments do not need an Arena to manage native memory.

## 3. Three Layers of Protection of `MemorySegment`

MemorySegment reduces memory-access risks through checks performed at access time:

1. **Spatial safety – spatial bounds:** read/write operations cannot exceed the segment's size.
2. **Temporal safety – temporal bounds:** operations cannot be performed after the segment's scope has expired, for instance after the Arena has closed.
3. **Thread-access checks – thread bounds:** native segments must be accessed in accordance with the type of Arena that created them.

Thus, a valid access must lie within the segment's bounds, occur while the scope is still alive, and come from a thread permitted to access it. These checks help prevent out-of-bounds and use-after-free bugs common when working with native pointers.

`MemorySegment` does not automatically synchronize data. A segment accessed from multiple threads can still suffer data races if threads read/write the same memory region without coordination.

## 4. `Arena` Manages Native Memory Lifecycles

Native memory is not managed by GC like ordinary Java objects. `Arena` groups allocations into a scope and determines when the memory is freed. An Arena also specifies which threads can access segments allocated from it.

There are four main ways to create an Arena:

| Arena | Lifecycle | Manual Close | Multithreaded Access | Suitable Cases |
| --- | --- | --- | --- | --- |
| `Arena.ofConfined()` | Bounded | Yes | No; owner thread only | Good default for synchronous work in a single thread. |
| `Arena.ofShared()` | Bounded | Yes | Yes | When multiple threads need to access the same segment. |
| `Arena.ofAuto()` | Bounded, GC-managed | No | Yes | When an explicit close point cannot be determined; non-deterministic deallocation timing. |
| `Arena.global()` | Unbounded | No | Yes | Data needing to live for the entire runtime; must accept never freeing native memory. |

For allocations with a clear scope, prefer `Arena.ofConfined()` with try-with-resources:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(4 * ValueLayout.JAVA_INT.byteSize());

    segment.setAtIndex(ValueLayout.JAVA_INT, 0, 100);
    segment.setAtIndex(ValueLayout.JAVA_INT, 1, 200);
    segment.setAtIndex(ValueLayout.JAVA_INT, 2, 300);
    segment.setAtIndex(ValueLayout.JAVA_INT, 3, 400);

    System.out.println(segment.getAtIndex(ValueLayout.JAVA_INT, 2)); // 300
} // Arena closes and native memory is freed here.
```

When the Arena closes successfully, its scope expires and all segments allocated from that Arena can no longer be accessed. Attempting to read/write after closing throws `IllegalStateException`.

Do not retain a segment outside the Arena's ownership scope if external code might use it after the Arena has closed. Lifecycle ownership should be clear: the place that creates the Arena is responsible for closing it after all operations using the segments have completed.

## 5. Choosing the Right Arena Type

### Confined: Default Choice for a Single Thread

`Arena.ofConfined()` binds the Arena to the thread that created it. Only the owner thread can allocate, access segments, and close the Arena. If another thread accesses or closes it, the API throws `WrongThreadException`.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(128);
    // Use segment in the current thread.
}
```

Thread confinement keeps access control simple and avoids unnecessary synchronization. Use it when all native memory work takes place within a single processing thread.

### Shared: When Multiple Threads Need the Same Region

`Arena.ofShared()` has no owner thread. Multiple threads can access segments allocated from the Arena and any thread can close the Arena. Closing is guarded so no valid access occurs after the scope has expired.

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(1024);
    // Segment can be passed to other threads while the Arena remains open.
    // The application must still synchronize if threads concurrently read/write overlapping regions.
}
```

Shared solves only thread accessibility and lifecycle; it does not automatically make data thread-safe. If threads work on non-overlapping slices, coordination is usually simpler. If they modify the same region concurrently, locks, appropriate atomic/VarHandle operations, or another synchronization protocol are required.

### Auto and Global: Use Only When Manual Lifecycle Is Unsuitable

`Arena.ofAuto()` allows segments to be accessed from multiple threads and lets GC decide when to free memory once the Arena and its segments are no longer reachable. Deallocation timing is non-deterministic; do not use it when resources must be freed immediately after an operation.

`Arena.global()` has an unbounded lifecycle and cannot be closed. Every segment allocated from the global Arena lives for the entire lifetime of the process. Avoid using global for large, repeated, or request-scoped allocations because native memory will not be reclaimed during execution.

## 6. `MemoryLayout` Describes Data Structures

When you only need a sequence of bytes, you can allocate by byte count. But for structured data, `MemoryLayout` describes size, alignment, byte order, and relationships between components.

Common layouts:

| Layout | Meaning |
| --- | --- |
| `ValueLayout` | A single value such as `JAVA_INT`, `JAVA_LONG`, `JAVA_DOUBLE`. |
| `SequenceLayout` | A sequence of elements sharing the same layout. |
| `StructLayout` | Fields placed sequentially according to the layout. |
| `UnionLayout` | Multiple fields sharing the same memory region. |
| `PaddingLayout` | Padding regions for alignment or ABI representation. |

Example allocating an array of 10 integers using a sequence layout:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

MemoryLayout numbersLayout =
    MemoryLayout.sequenceLayout(10, ValueLayout.JAVA_INT);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment numbers = arena.allocate(numbersLayout);

    for (long i = 0; i < 10; i++) {
        numbers.setAtIndex(ValueLayout.JAVA_INT, i, (int) (i * 10));
    }

    for (long i = 0; i < 10; i++) {
        System.out.println(numbers.getAtIndex(ValueLayout.JAVA_INT, i));
    }
}
```

`arena.allocate(numbersLayout)` automatically obtains the size and alignment from the layout. This is less error-prone than calculating byte counts and offsets manually with scattered constants.

## 7. Reading/Writing a Struct with `VarHandle`

A native struct typically contains multiple fields with specific offsets and alignments. You can describe the structure with `structLayout`, name the fields, and then create a `VarHandle` via layout paths:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

MemoryLayout pointLayout = MemoryLayout.structLayout(
    ValueLayout.JAVA_INT.withName("x"),
    ValueLayout.JAVA_INT.withName("y")
);

VarHandle xHandle = pointLayout.varHandle(
    MemoryLayout.PathElement.groupElement("x")
);
VarHandle yHandle = pointLayout.varHandle(
    MemoryLayout.PathElement.groupElement("y")
);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment point = arena.allocate(pointLayout);

    xHandle.set(point, 0L, 5);
    yHandle.set(point, 0L, 8);

    int x = (int) xHandle.get(point, 0L);
    int y = (int) yHandle.get(point, 0L);
    System.out.println("(" + x + ", " + y + ")"); // (5, 8)
}
```

With a layout path pointing to a field in a struct, the VarHandle accepts the segment and a base offset; value types are checked against the layout. When working with C structs, you must accurately describe padding, alignment, byte order, and platform ABI rules. Do not assume default Java layouts automatically match every C struct.

## 8. Alignment and Byte Order

An access operation requires a layout compatible with the address and alignment of the memory region. `ValueLayout.JAVA_INT` describes an `int` with size and alignment matching the Java primitive, while using native byte order.

If data is written in a specific byte order, specify the order explicitly:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

var bigEndianInt = ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
int value = segment.get(bigEndianInt, 0);
```

When reading file formats or network protocols, do not assume the data's byte order matches the byte order of the host machine. Use a layout with the byte order specified by the format specification.

Incorrect alignment can cause access operations to fail. If data has a packed or unaligned layout, describe the appropriate alignment with an adjusted layout instead of assuming every field is naturally aligned.

## 9. Slice: Dividing Memory into Tighter-Bounded Parts

`asSlice(offset, size)` creates a new segment sharing backing memory with the original segment, but with smaller spatial bounds:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment all = arena.allocate(8 * ValueLayout.JAVA_INT.byteSize());

    for (long i = 0; i < 8; i++) {
        all.setAtIndex(ValueLayout.JAVA_INT, i, (int) i);
    }

    long offset = 2 * ValueLayout.JAVA_INT.byteSize();
    long size = 3 * ValueLayout.JAVA_INT.byteSize();
    MemorySegment middle = all.asSlice(offset, size);

    System.out.println(middle.getAtIndex(ValueLayout.JAVA_INT, 0)); // 2
    System.out.println(middle.getAtIndex(ValueLayout.JAVA_INT, 2)); // 4
}
```

A slice does not copy data. Writing to a slice modifies the corresponding memory in the original segment. A slice inherits the scope of the original segment, so when the Arena closes, both the original segment and all slices become invalid.

Slices are useful when dividing a buffer among components or threads processing separate regions. Always specify offset and size in bytes; when operating by element, multiply the index by `layout.byteSize()` or use `getAtIndex`/`setAtIndex` to avoid unit mix-ups.

## 10. Copying Data and Converting Between Heap/Off-Heap

Not all data belongs off-heap. If data is solely for Java computation, arrays or collections are usually simpler. `MemorySegment` can wrap an existing array when you need to use the same access API:

```java
int[] heapValues = {1, 2, 3, 4};
MemorySegment heapSegment = MemorySegment.ofArray(heapValues);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeCopy = arena.allocate(heapSegment.byteSize(), ValueLayout.JAVA_INT.byteAlignment());
    MemorySegment.copy(heapSegment, 0, nativeCopy, 0, heapSegment.byteSize());

    System.out.println(nativeCopy.getAtIndex(ValueLayout.JAVA_INT, 3)); // 4
}
```

Here, the native segment holds a copy of the data. Modifying one side does not automatically update the other. Clearly distinguish which segment is the source, which is the copy, and who owns the lifecycle.

## 11. Mapping a File Region as a `MemorySegment`

For large files or structured formats, `FileChannel.map(..., arena)` can map a file region into a memory segment. The segment's scope is tied to the passed Arena:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
         Path.of("data.bin"),
         StandardOpenOption.READ);
     Arena arena = Arena.ofConfined()) {

    MemorySegment mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        0,
        channel.size(),
        arena
    );

    System.out.println("Mapped bytes: " + mapped.byteSize());
}
```

A mapped segment still has bounds and a lifetime. When the Arena closes, the segment can no longer be accessed. For files that may be modified concurrently by other processes, the application must clearly define synchronization policies and data consistency.

## 12. Common Errors and How to Avoid Them

| Error | Cause | Resolution |
| --- | --- | --- |
| `IndexOutOfBoundsException` | Offset or index exceeds the segment. | Check `byteSize()`, use layouts and slices with explicit sizes. |
| `IllegalStateException` | Accessing segment after Arena closes. | Keep operations within the Arena's ownership scope; do not return segments outside their lifetime. |
| `WrongThreadException` | Another thread accesses a confined segment or closes a confined Arena. | Use the same owner thread or choose a shared Arena when multithreading is genuinely needed. |
| `IllegalArgumentException` due to alignment | Layout requires alignment incompatible with the offset/address. | Describe alignment matching the data or use an unaligned layout when the format allows. |
| Continuously growing native memory | Using global/auto Arena for short-lived allocations or forgetting to close Arena. | Use confined/shared Arena with `try`-with-resources. |
| Data race | Multiple threads modify memory without coordination. | Split into non-overlapping slices or use an appropriate synchronization mechanism. |
| Wrong struct data | Layout does not match ABI/file padding, alignment, or byte order. | Check native specification and describe the layout completely. |

### Do Not Retain a Segment After Closing the Arena

```java
MemorySegment escaped;
try (Arena arena = Arena.ofConfined()) {
    escaped = arena.allocate(8);
}

// Wrong: scope is closed, segment can no longer be accessed.
// escaped.get(ValueLayout.JAVA_BYTE, 0);
```

Return copied Java data out of the Arena scope if the caller needs to retain it longer, or transfer Arena/segment ownership under an explicit lifetime contract.

## 13. Restricted Methods and Native Access

FFM includes some restricted methods that operate on native addresses lacking sufficient size or lifetime information. For example, `MemorySegment.reinterpret(...)` can attach caller-supplied bounds and scope to an address; if the information is wrong, the operation can lead to memory corruption or JVM crashes.

Do not use `reinterpret`, raw addresses, or unbounded pointer operations as a convenient way to bypass the segment safety model. Use restricted methods only when implementing a low-level native integration layer, after verifying the ownership, size, alignment, and lifetime contracts from the native side.

Restricted methods and foreign function calls are subject to the JDK's native access policy. When a module genuinely needs those operations, enable native access for the exact module (or `ALL-UNNAMED` for classpath applications) according to the deployed JDK's instructions, for example:

```bash
java --enable-native-access=ALL-UNNAMED -cp out com.example.NativeApp
```

This flag is not needed simply to use ordinary MemorySegment/Arena operations such as allocation, reading, writing, and slicing. Restrict native access to the smallest scope necessary; do not enable it globally for the application if only one module performs native integration.

## 14. When Should FFM Be Used Over Other Solutions?

- Use **Java arrays/collections** when data is small, belongs to a normal Java lifecycle, and does not need to be shared with native code. This is usually the simplest choice.
- Use **`MemorySegment` and `Arena`** when off-heap memory with explicit bounds, lifetime, and thread-access checks is needed; or when representing native/file-mapped data.
- Use **MemoryLayout/VarHandle** when reading/writing structs, sequences, or ABI-governed data without scattering manual offsets and byte calculations.
- Use **FFM Linker** when calling native functions or creating upcall stubs. This is the foreign-function part of FFM; native-access policies and library ABIs must be followed.
- Avoid exposing raw addresses or segments with unclear lifetimes in public APIs. If data must be returned to callers, consider copying to Java objects or designing an object that owns the Arena and is explicitly closeable.

## 15. Checklist When Working with Native Memory

- [ ] Choose a heap segment if the data still belongs to a Java array/object lifecycle.
- [ ] Choose an Arena with a short lifecycle and an identifiable close point.
- [ ] Prefer `Arena.ofConfined()` if only one thread accesses it.
- [ ] Use `Arena.ofShared()` only when there is a genuine multithreaded access requirement.
- [ ] Do not use `Arena.global()` for allocations that need to be reclaimed.
- [ ] Use `MemoryLayout` to describe size, alignment, byte order, and data structure.
- [ ] Check lifetime before sharing a segment outside the Arena's scope.
- [ ] Synchronize shared read/write operations; a thread-safe Arena does not mean data itself is thread-safe.
- [ ] Avoid restricted methods if ordinary safe APIs already meet the need.
- [ ] Test against the actual native ABI and platforms supported by the application.

## References

- [JEP 454 – Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API finalized in Java 22.
- [Java SE 25 API – `MemorySegment`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemorySegment.html): heap/native/mapped segments, bounds, access, slicing, and restricted methods.
- [Java SE 25 API – `Arena`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/Arena.html): lifecycle, confined/shared/auto/global arenas, and native memory management.
- [Java SE 25 API – `MemoryLayout`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/foreign/MemoryLayout.html): value, sequence, struct, union, alignment, and layout paths.
- [Oracle Java 25 – Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/25/core/memory-segments-and-arenas.html): guide to using segments and arenas.
- [Oracle Java 25 – Memory Layouts and Structured Access](https://docs.oracle.com/en/java/javase/25/core/memory-layouts-and-structured-access.html): struct layouts, sequence layouts, and VarHandle.
- [Oracle Java 25 – Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/25/core/foreign-function-and-memory-api.html): overview of FFM, memory access, native calls, mapped files, and restricted methods.
