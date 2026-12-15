# Scope, Memory Bounds, and Resource Lifecycles

The Foreign Function & Memory API (FFM API) provides a way to work with off-heap memory regions and native data using checked Java types. The central component is MemorySegment: an object representing a contiguous memory region with a defined size and a scope managing its lifetime. Arena allocates native segments and determines when memory is freed and which threads are permitted to access it.

**The FFM API has been a stable Java API since JDK 22 via JEP 454 and continues to be stable in JDK 27.** No preview flag or incubator module is needed to use Arena, MemorySegment, and MemoryLayout. This article focuses on three safety guarantees that must be understood separately: spatial bounds, temporal bounds, and thread confinement. An access operation must also satisfy the layout's alignment requirements.

## 1. MemorySegment and Arena

MemorySegment represents a contiguous memory region. That region can reside on the Java heap or off-heap:

| Segment Type | Backing Memory | Common Creation | Lifecycle Management |
|---|---|---|---|
| Heap segment | Inside the heap, typically a Java array or Buffer | MemorySegment.ofArray(array), MemorySegment.ofBuffer(buffer) | Java object and automatic scope keep backing memory reachable |
| Native segment | Outside the Java heap | Arena.allocate(...) or SegmentAllocator.allocate(...) | Arena determines lifecycle and deallocation timing |
| Mapped segment | A file region mapped into memory | FileChannel.map(..., arena) | Arena controls lifetime and unmapping |

MemorySegment does not itself own a memory region in the sense of being able to free it on its own. A segment is a bounded handle to backing memory. For native segments, Arena is the object managing the lifecycle. Multiple segments can belong to the same Arena; closing the Arena invalidates all segments belonging to its scope.

Arena also implements SegmentAllocator. In addition to allocate by byte size and alignment, you can use allocate with MemoryLayout or allocateFrom to allocate and initialize data in one step.

## 2. Three Safety Bounds of MemorySegment

Every read/write operation through MemorySegment is checked against the bounds carried by the segment.

### Spatial Bounds

Each segment has a starting address and byteSize. These two pieces of information define the byte range that the segment is permitted to access. An operation cannot read or write outside that range.

For example, a 16-byte segment can access a 4-byte int value only at offset 0, 4, 8, or 12 if the layout requires 4-byte alignment. Accessing an int at offset 16 would exceed the bounds, because the 4-byte value would lie outside the segment.

### Temporal Bounds

Each segment is associated with a MemorySegment.Scope. The scope models the lifetime of the backing memory. When the scope is no longer alive, the segment cannot be accessed, even if a Java variable still holds a reference to the segment.

For native segments allocated from a closeable Arena, the scope remains alive from when the Arena is created until the Arena closes successfully. With an automatic scope, the scope stays alive while the memory and its managing objects remain reachable; GC may reclaim it afterward.

### Thread Confinement

A segment can be accessed only from the threads permitted by the Arena. Heap segments can be accessed from any thread. Native segments allocated from a confined Arena can be accessed only by the owner thread; native segments from shared, automatic, or global Arenas can be accessed from multiple threads.

Thread confinement is a separate rule from lifetime. A scope being alive does not mean every thread is permitted to access that segment.

### Alignment

Each ValueLayout specifies size, Java type, byte order, and alignment. The access offset must produce an address matching the layout's alignment. For example, ValueLayout.JAVA_INT has 4-byte alignment; an incompatible offset can throw IllegalArgumentException even if still within byteSize.

## 3. Accessing by Byte Offset and ValueLayout

The get and set methods take a ValueLayout along with an offset in bytes:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class SegmentAccessExample {
    public static void main(String[] args) {
        MemoryLayout layout =
                MemoryLayout.sequenceLayout(4, ValueLayout.JAVA_INT);

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment numbers = arena.allocate(layout);

            numbers.set(ValueLayout.JAVA_INT, 0, 10);
            numbers.set(ValueLayout.JAVA_INT, 4, 20);
            numbers.set(ValueLayout.JAVA_INT, 8, 30);
            numbers.set(ValueLayout.JAVA_INT, 12, 40);

            int third = numbers.get(ValueLayout.JAVA_INT, 8);
            System.out.println(third);
        }
    }
}
~~~

Offset 8 means the 8th byte from the start of the segment, not the 8th element. Because each int takes 4 bytes, the third element begins at offset 8.

When working with homogeneous arrays, the index-based methods are easier to read:

~~~java
numbers.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
numbers.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
numbers.setAtIndex(ValueLayout.JAVA_INT, 2, 30);

int third = numbers.getAtIndex(ValueLayout.JAVA_INT, 2);
~~~

getAtIndex and setAtIndex convert the index to an offset by multiplying index by the layout's byteSize. An index is an element index; the offset of get/set is a byte count. Do not mix these two calculations.

ValueLayout also specifies byte order. Built-in layouts like JAVA_INT use native byte order. When reading a file format or protocol with a fixed byte order, create a layout with the specified byte order, such as ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN), rather than assuming the data format matches the machine's byte order.

## 4. Bounds and Alignment Checks

An access operation must satisfy all of the following simultaneously:

1. The segment's scope is still alive.
2. The current thread is permitted to access the segment.
3. The offset and layout size lie completely within byteSize.
4. The target address satisfies the layout's alignment.
5. For write operations, the segment is not read-only.

Common errors:

| Violated Condition | Typical Exception |
|---|---|
| Offset or read/write range exceeds byteSize | IndexOutOfBoundsException |
| Scope has been invalidated or Arena is closed | IllegalStateException |
| Thread lacks permission to access confined segment | WrongThreadException |
| Offset does not satisfy layout alignment | IllegalArgumentException |
| Writing to a read-only segment | IllegalArgumentException |

For example, with a 16-byte segment holding four ints:

~~~java
numbers.get(ValueLayout.JAVA_INT, 16); // IndexOutOfBoundsException
numbers.get(ValueLayout.JAVA_INT, 1);  // IllegalArgumentException due to alignment
~~~

The first line starts at offset 16 so there are no longer 4 bytes available for an int. The second line is inside the 16-byte region, but the address does not satisfy the 4-byte alignment of JAVA_INT. A layout with smaller alignment can be used when the binary format genuinely specifies unaligned data:

~~~java
var unalignedInt = ValueLayout.JAVA_INT.withByteAlignment(1);
int value = numbers.get(unalignedInt, 1);
~~~

Lower alignment only when the data structure permits it. Do not use a 1-byte aligned layout as a way to hide an incorrectly calculated offset or struct layout.

## 5. Slicing Narrows Memory Region Bounds

asSlice creates a new segment pointing into part of the same backing memory. It does not allocate or copy data. The new segment has a starting address shifted by offset and a byteSize less than or equal to the original segment.

~~~java
MemorySegment whole = arena.allocate(64);

// Slice starts at byte 16 and is 12 bytes long.
MemorySegment record = whole.asSlice(16, 12);

// Only 12 bytes can be accessed in this slice.
record.set(ValueLayout.JAVA_INT, 0, 100);
record.set(ValueLayout.JAVA_INT, 4, 200);
record.set(ValueLayout.JAVA_INT, 8, 300);
~~~

A slice has tighter spatial bounds than the original segment. Accessing offset 12 with a 4-byte layout exceeds the slice's bounds, even though that address might still lie inside the original segment. This is a way to divide a large region into smaller parts so each component can operate only on the portion of data it owns.

A slice inherits the temporal bounds and thread access rules of the source segment. When the original segment's Arena closes, all slices also become inaccessible. Creating a slice does not extend memory lifetime.

When slicing by MemoryLayout, the API also checks the layout's alignment:

~~~java
MemorySegment intField =
        whole.asSlice(16, ValueLayout.JAVA_INT);
int value = intField.get(ValueLayout.JAVA_INT, 0);
~~~

Slicing by layout is useful when reading structs or data fields with known size and alignment. For complex structures, describe the whole structure with MemoryLayout rather than manually adding offsets with magic numbers.

## 6. Scope and Alive State

Scope is the object that models lifetime. It can be queried:

~~~java
boolean alive = segment.scope().isAlive();
~~~

isAlive only indicates whether the backing memory is still valid according to its scope. It does not replace thread access, bounds, or alignment checks. A segment can still be alive yet inaccessible from the current thread; or the thread may be allowed access while the requested offset is out of bounds.

An Arena's scope can be closed explicitly or managed automatically:

- Global scope is never invalidated.
- Automatic scope stays alive while related memory remains reachable and can be reclaimed by GC afterward.
- Confined and shared scopes are invalidated when the corresponding Arena closes successfully.
- Heap segments from Java arrays have an automatic scope that keeps the backing array reachable while the segment remains reachable.

Scope is not a reference counter incremented/decremented manually by the application. Let the Arena or corresponding management mechanism govern lifetime; do not try to simulate lifecycles yourself by retaining or clearing a segment variable.

## 7. Four Arena Types and How to Choose

Arena determines when native memory is freed and which threads can access segments. JDK 27 has four ways to create an Arena:

| Arena | Lifetime | Explicit Close | Accessible Threads | Use Case |
|---|---|---|---|---|
| Arena.ofConfined() | Bounded, application-managed | Yes, by owner thread | Owner thread only | Good default for synchronous single-thread operations |
| Arena.ofShared() | Bounded, application-managed | Yes, by any thread | Any thread | Native data shared across multiple threads |
| Arena.ofAuto() | Bounded, GC-managed | No; close throws UnsupportedOperationException | Any thread | When lifetime depends on reachability and exact deallocation timing is not needed |
| Arena.global() | Unbounded | No; close throws UnsupportedOperationException | Any thread | Native data needing to live for the entire runtime |

### Confined Arena

A confined Arena has an owner thread, normally the thread that created the Arena. Only the owner thread can allocate, access, and close the Arena. Accessing a segment from another thread or closing the Arena from another thread throws WrongThreadException.

A confined Arena is usually the best default choice for a unit of work: allocate native data, call a library or process data, copy results back to Java, and close the Arena immediately upon completion.

### Shared Arena

A shared Arena has no owner thread. Any thread can access segments and any thread can close the Arena. Lifecycle coordination is needed so it is closed only after all work using the segments has finished.

A shared Arena enforces the segment's lifetime and thread-access rules; it does not automatically synchronize data reads and writes. If multiple threads modify the same memory region concurrently, the application still needs locks, VarHandles with appropriate memory ordering, atomic operations, or splitting the segment into non-overlapping regions.

close can fail with IllegalStateException if an Arena's segment is concurrently accessed in certain cases, such as when in use by a downcall method handle. Stop and join tasks using the memory before closing the Arena.

### Automatic Arena

An automatic Arena allows access from multiple threads, but deallocation timing is decided by GC. Memory becomes eligible for reclamation only when the Arena and associated segments are no longer reachable. Reclamation timing is non-deterministic.

Do not use Arena.ofAuto() if the application needs to close a file mapping or free native memory at a specific point. Assigning segment = null does not mean memory is freed immediately.

### Global Arena

A global Arena provides an unbounded lifetime and access from any thread. Segments allocated from a global Arena are not freed during the runtime. Calling close throws UnsupportedOperationException.

Use a global Arena only when a program-wide lifetime is genuinely appropriate. Do not use it for temporary buffers, requests, file mappings, or data that can be freed earlier.

## 8. Managing Resources with try-with-resources

For native resources needing deterministic lifecycles, prefer Arena.ofConfined() in try-with-resources:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeBufferExample {
    static byte[] copyResult() {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment nativeBuffer = arena.allocate(4);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 0, (byte) 10);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 1, (byte) 20);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 2, (byte) 30);
            nativeBuffer.set(ValueLayout.JAVA_BYTE, 3, (byte) 40);

            return nativeBuffer.toArray(ValueLayout.JAVA_BYTE);
        }
    }
}
~~~

toArray creates a copy on the Java heap. Therefore, the returned byte array remains usable after the Arena closes. Returning nativeBuffer directly would hand the caller a segment whose scope is about to be invalidated when the method returns.

Do not return a segment belonging to a local confined Arena if the caller does not own and control that Arena. If an API must return a segment to the caller, clearly specify who owns the Arena, who has the right to close it, and which object the segment's lifetime is bound to.

When an Arena closes successfully:

- Its scope transitions to non-alive.
- All segments allocated from the Arena lose accessibility.
- The corresponding native memory region is freed.
- Slices and views inheriting that scope also lose accessibility.

Reading a segment after closing throws IllegalStateException. close is not idempotent: calling close a second time on an already-closed Arena also throws IllegalStateException. Using try-with-resources prevents forgetting to close and ensures closing whether the block finishes normally or via an exception.

## 9. Distinguishing Segment Lifetime from Java Object Lifetime

A Java variable holding a reference to a MemorySegment can still exist after the native memory has been freed. A live Java reference does not mean the backing memory is still valid.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class LifetimeExample {
    public static void main(String[] args) {
        MemorySegment escaped;

        try (Arena arena = Arena.ofConfined()) {
            escaped = arena.allocate(8);
            escaped.set(ValueLayout.JAVA_LONG, 0, 123L);
            System.out.println(escaped.scope().isAlive()); // true
        }

        System.out.println(escaped.scope().isAlive()); // false

        // escaped.get(ValueLayout.JAVA_LONG, 0);
        // IllegalStateException: scope has been invalidated.
    }
}
~~~

This is temporal safety: the API detects access after the lifetime has ended and rejects the operation. Do not rely on a reference still existing to conclude that native memory has not been freed.

## 10. Heap Segments Do Not Need Explicitly Closed Arenas

Not every MemorySegment needs an Arena. For example, ofArray creates a segment pointing directly into a Java array's memory:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class HeapSegmentExample {
    public static void main(String[] args) {
        int[] values = { 10, 20, 30 };
        MemorySegment segment = MemorySegment.ofArray(values);

        segment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);
        System.out.println(values[1]); // 99
    }
}
~~~

The segment and the array share the same memory; ofArray does not copy data. An automatic scope keeps the array reachable while the segment remains reachable, and the segment can be accessed from any thread. There is no native resource requiring close.

MemorySegment.ofBuffer also creates a view over a Buffer's backing memory. If the Buffer is a direct buffer, the segment is a native segment and an automatic scope keeps the Buffer reachable. If the Buffer was created from a segment via asByteBuffer(), a segment created back from that Buffer reuses the original scope. Do not assume every segment from a Buffer has the same memory kind or the same lifetime.

## 11. Lifecycle of Memory-Mapped Files

Modern JDKs allow FileChannel.map to return a MemorySegment, with its lifetime governed by the passed Arena. When the Arena closes, the mapped segment is unmapped:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class MappedFileExample {
    static byte firstByte(Path path) throws IOException {
        try (FileChannel channel =
                     FileChannel.open(path, StandardOpenOption.READ);
             Arena arena = Arena.ofConfined()) {

            if (channel.size() == 0) {
                throw new IllegalArgumentException("File is empty");
            }

            MemorySegment mapped = channel.map(
                    FileChannel.MapMode.READ_ONLY,
                    0,
                    channel.size(),
                    arena);

            return mapped.get(ValueLayout.JAVA_BYTE, 0);
        }
    }
}
~~~

FileChannel and Arena are two separate resources, so manage both with try-with-resources. The mapped segment has the Arena's lifetime; when the Arena closes, the mapping is released. With READ_ONLY, the segment does not permit writes.

Do not allow another program to truncate or alter the file structure while accessing a mapped segment. If the backing file is truncated, part of the mapping can become inaccessible; access operations can throw an unspecified exception at access time or later. For writable mappings, use force() when needed to request flushing updates to storage according to the API and OS contract.

## 12. Raw Addresses and reinterpret Are High-Risk Areas

MemorySegment.ofAddress(long) creates a native segment of size 0. It represents an address, but grants no permission to access data at that address. Any direct access exceeds the zero-length bounds.

The reinterpret methods can create an alias for the same address while changing size or scope. These are restricted methods of the Java platform. If a size larger than the actual memory region is declared or an improper lifetime is attached, the JVM can crash or data can suffer memory corruption. Ordinary bounds checks cannot verify how many bytes an arbitrary native pointer truly points to.

Use reinterpret only when a native contract specifies the exact size, alignment, ownership, and lifetime of the memory region. Do not use it to bypass IndexOutOfBoundsException, arbitrarily expand a zero-length segment, or retain a pointer after a native library has freed the memory.

## 13. Coordinating Lifetime and Multithreaded Access

A shared Arena allows multiple threads to access the same segment, but the application must coordinate data and close timing:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class SharedArenaExample {
    public static void main(String[] args) throws InterruptedException {
        try (Arena arena = Arena.ofShared()) {
            MemorySegment result = arena.allocate(ValueLayout.JAVA_INT);

            Thread worker = Thread.ofPlatform().start(
                    () -> result.set(ValueLayout.JAVA_INT, 0, 42));

            worker.join();
            int value = result.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        }
    }
}
~~~

The main thread waits for the worker to finish before reading and before the Arena closes. This is the lifecycle rule to uphold in real programs: every task using a segment must complete before the owner closes the Arena.

If multiple threads update the same memory region concurrently, a shared Arena does not automatically create atomicity or happens-before for the data. Use appropriate synchronization or divide the segment into non-overlapping slices. If only one thread needs to operate on the memory, a confined Arena is usually simpler and has lower thread-checking overhead.

## 14. Current FFM API and Legacy Memory APIs

The FFM API was finalized in JDK 22 via JEP 454. From Java 22 onward, the primary types to use are:

- java.lang.foreign.MemorySegment to represent a memory region.
- java.lang.foreign.Arena to manage native memory and lifetimes.
- java.lang.foreign.MemorySegment.Scope to query lifetime state.
- java.lang.foreign.MemoryLayout and ValueLayout to describe size, type, alignment, and byte order.
- java.lang.foreign.SegmentAllocator to allocate segments from an allocator or Arena.

Do not use old examples from preview rounds based on MemoryAddress, MemorySession, or SegmentScope as if they were the current API. Those names and lifecycle mechanisms belong to older designs prior to JEP 454.

Java 23 also deprecated for removal the memory-access methods of sun.misc.Unsafe via JEP 471. Starting in JDK 24, the first call to these memory-access methods emits a runtime warning. For heap data and structured access, prefer VarHandle or standard Java APIs; for native memory, prefer the FFM API. Do not build new lifecycle management mechanisms on Unsafe or manually call malloc/free via raw pointers when FFM meets the need.

With current Arena, MemorySegment, and MemoryLayout, there is no need to enable --enable-preview. Restricted methods like reinterpret or certain native linking operations may require separate native access permissions; that does not mean the entire FFM API is preview.

## 15. Safe Memory Design Checklist

- Determine whether memory is heap, native, or memory-mapped before selecting how to manage lifetime.
- For temporary native memory, prefer Arena.ofConfined() in try-with-resources.
- Use Arena.ofShared() only when multiple threads genuinely need to access the same segment; coordinate stopping tasks before calling close.
- Do not use Arena.ofAuto() or Arena.global() if resources must be freed at a deterministic time.
- Check byteSize, offset, layout.byteSize, and alignment before designing access operations.
- Use asSlice to narrow access permissions by data region rather than passing a whole large segment to every component.
- Remember that slices inherit the scope and thread confinement of the original segment.
- Do not retain segments outside the lifetime of their owning Arena; if data must live longer, copy to the Java heap or transfer Arena ownership explicitly.
- Distinguish isAlive from isAccessibleBy; one checks lifetime, the other checks thread access.
- Synchronize contents when multiple threads read/write concurrently; shared Arena handles only accessibility and lifetime.
- Avoid raw addresses and reinterpret unless a native contract specifies exact size and lifetime.
- Do not use sun.misc.Unsafe memory-access methods deprecated for removal in Java 23.

## Conclusion

MemorySegment provides spatial bounds via address and byteSize, temporal bounds via Scope, plus alignment and thread access checks for each operation. Arena manages native memory lifecycles: confined fits a single thread and deterministic lifetime; shared is for coordinated multithreaded access; automatic leaves reclamation timing to GC; global keeps memory for the lifetime of the process. In modern code, choose the Arena with the shortest lifetime that satisfies the job, use slices to narrow access regions, and never let a segment escape its owning scope.

## References

- [JEP 454 — Foreign Function & Memory API (Final), JDK 22](https://openjdk.org/jeps/454)
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal, JDK 23](https://openjdk.org/jeps/471)
- [Java SE 27 API — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Java SE 27 API — MemorySegment.Scope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.Scope.html)
- [Java SE 27 API — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html)
- [Java SE 27 API — SegmentAllocator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SegmentAllocator.html)
- [Java SE 27 API — ValueLayout](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [Java SE 27 API — FileChannel.map with Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Oracle Java 27 Guide — Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html)
- [Oracle JDK 27 Migration Guide — Plan for Removal of sun.misc.Unsafe](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html)
