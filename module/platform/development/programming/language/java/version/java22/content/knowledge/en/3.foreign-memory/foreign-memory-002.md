# MemorySegment: On-Heap and Off-Heap Memory, Size, and Address

**MemorySegment** is the central API of the Foreign Function & Memory (FFM) API, finalized in Java 22 through JEP 454. This API continues to be used in modern JDKs, including JDK 27. This article uses the final API in package **java.lang.foreign**, not the older incubator versions.

A **MemorySegment** describes a contiguous region of memory and provides ways to read from and write to that memory. A segment does not necessarily allocate memory itself: it can be a view over an existing Java array, a native memory region allocated by an Arena, or memory mapped from a file. Every segment has a defined size, address, access scope, and lifetime.

## 1. Two Types of Memory: Heap and Native

The FFM API distinguishes two main kinds of segments:

- **Heap segment (on-heap):** a memory region located inside the Java heap and backed by a Java object, typically a primitive array.
- **Native segment (off-heap):** a memory region located outside the Java heap. Such a segment is usually created by an Arena or represents memory mapped from a file.

Both types share common operations such as **get**, **set**, **getAtIndex**, **setAtIndex**, and **asSlice**. Because of this, data-processing code does not have to change completely just because data moves from the heap to native memory.

| Characteristic | Heap segment | Native segment |
|---|---|---|
| Memory location | Inside the Java heap | Outside the Java heap |
| Common creation method | **MemorySegment.ofArray(array)** | **arena.allocate(byteSize, byteAlignment)** |
| Backing memory | Existing Java array; does not copy the array when creating the segment | Native memory allocated by an Arena, or memory mapped from a file |
| Memory management | The Garbage Collector manages the backing object; the segment keeps that object reachable | The Arena manages the lifetime of the native memory |
| Address | Logical address/offset within the backing region, not a physical pointer | Native address of the memory region |
| Multi-threaded access | Can be accessed from any thread | Depends on the Arena type, such as confined or shared |
| End of lifetime | The array is reclaimed when no longer reachable | Memory is released when the corresponding Arena closes or according to the chosen Arena mechanism |

A heap segment is not a copy of the array. Writing data through the segment also modifies the backing array; writing directly to the array makes the new value visible when reading through the segment.

A native segment does not reside in the Java heap, so it is not reclaimed in the usual way of Java objects. You must clearly determine when the memory is released and ensure the segment is not accessed after that point.

## 2. Creating a Heap Segment from a Java Array

Use the **MemorySegment.ofArray(...)** factory methods to create a segment from a primitive array. The following example creates a segment over an `int` array:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

class HeapSegmentExample {
    public static void main(String[] args) {
        int[] values = {10, 20, 30, 40};

        MemorySegment numbers = MemorySegment.ofArray(values);

        System.out.println(numbers.isNative()); // false
        System.out.println(numbers.byteSize()); // 16
        System.out.println(numbers.address());  // 0

        System.out.println(
                numbers.getAtIndex(ValueLayout.JAVA_INT, 2)
        ); // 30

        numbers.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

        System.out.println(values[1]); // 99
    }
}
~~~

Explanation:

1. **MemorySegment.ofArray(values)** creates a heap segment backed by the **values** array itself; it does not create a data copy.
2. The array has four `int` elements, each occupying four bytes, so **byteSize()** returns 16.
3. **isNative()** returns `false` because the segment resides on the heap.
4. **getAtIndex(ValueLayout.JAVA_INT, 2)** reads the `int` element at logical index 2.
5. **setAtIndex(...)** writes directly into the backing memory, so **values[1]** receives the value 99.

The heap segment keeps the backing array reachable for as long as the segment is in use. The array remains managed by the Garbage Collector; there is no need to call a manual free function.

The factory methods can accept other primitive arrays such as **byte[]**, **short[]**, **char[]**, **long[]**, **float[]**, and **double[]**. The segment size is calculated from the byte size of the backing array. The API does not have a **MemorySegment.ofArray(boolean[])** overload; if you need to represent a sequence of booleans in a segment, choose an explicit byte encoding or use a native segment with **ValueLayout.JAVA_BOOLEAN**.

## 3. Creating a Native Segment with Arena

Use **Arena** to allocate memory outside the heap. An Arena both allocates memory and defines the lifetime and thread-access rules for the segments created from it.

The following example allocates 32 bytes, aligned on an 8-byte boundary, and stores a `long` value:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

class NativeSegmentExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment data = arena.allocate(32, Long.BYTES);

            data.set(ValueLayout.JAVA_LONG, 0, 2026L);

            System.out.println(data.isNative()); // true
            System.out.println(data.byteSize()); // 32
            System.out.printf("0x%x%n", data.address());
            System.out.println(data.get(ValueLayout.JAVA_LONG, 0)); // 2026
        }
    }
}
~~~

In the example:

- **Arena.ofConfined()** creates an Arena that only allows the thread owning it to access the allocated segments.
- **allocate(32, Long.BYTES)** allocates a native memory region of size 32 bytes and alignment 8 bytes.
- **isNative()** confirms that this is a native segment.
- **address()** returns the starting address of the native memory region.
- Upon exiting the **try** block, the Arena closes automatically and the native memory is released.

The **byteAlignment** parameter is specified in bytes and must be a positive power of two. Choose an alignment suitable for the data type or native structure to be accessed. For example, memory holding `long` values typically requires 8-byte alignment.

### Choosing an Arena by Lifetime and Threading

| Arena type | Threads that can access | How lifetime ends | Use case |
|---|---|---|---|
| **ofConfined()** | Only the thread that created the Arena | Calling close; usually via try-with-resources | Native memory work on a single thread needing deterministic release |
| **ofShared()** | Multiple threads | Calling close after all operations have finished | When multiple threads need to access the segment together |
| **ofAuto()** | Multiple threads | Managed by Garbage Collector; release time is non-deterministic | When automatic lifetime is needed and releasing at an exact moment is not required |
| **global()** | Multiple threads | Cannot be closed; memory is never released | Memory that must persist for the entire JVM lifetime, used intentionally |

For local allocations, prefer **Arena.ofConfined()** with try-with-resources so that the native memory lifetime is clear. Use **ofShared()** when a segment must be shared among multiple threads; being concurrently accessible does not automatically guarantee the data is free from race conditions.

Do not use **Arena.global()** for temporary allocations because memory allocated from this Arena is never freed during the JVM lifetime. **Arena.ofAuto()** also does not replace deterministic lifetime management when an application needs to reclaim native memory immediately after a task.

## 4. Memory Size with byteSize()

Every MemorySegment provides the **byteSize()** method, which returns the size of the memory region in bytes as a **long**. The unit is bytes, not the number of elements, characters, or Java values.

Some basic sizes:

| Data type | Typical size | Example with a 4-element array |
|---|---:|---:|
| byte | 1 byte | 4 bytes |
| boolean | 1 byte in ValueLayout | 4 bytes if storing 4 boolean values in a segment |
| short, char | 2 bytes | 8 bytes |
| int, float | 4 bytes | 16 bytes |
| long, double | 8 bytes | 32 bytes |

Example:

~~~java
int[] numbers = {1, 2, 3, 4};
MemorySegment segment = MemorySegment.ofArray(numbers);

long sizeInBytes = segment.byteSize();
long expectedSize = (long) numbers.length * Integer.BYTES;

System.out.println(sizeInBytes);             // 16
System.out.println(sizeInBytes == expectedSize); // true
~~~

Casting **numbers.length** to **long** before multiplying ensures the size calculation expression is evaluated in `long` arithmetic. **byteSize()** itself also returns `long` to represent memory regions larger than Java array index limits.

### Byte Offset and Element Index

The **get(layout, offset)** and **set(layout, offset, value)** operations take an offset in bytes, relative to the start address of the segment.

Example with a segment containing `int` values:

~~~java
int[] values = {10, 20, 30, 40};
MemorySegment segment = MemorySegment.ofArray(values);

int second = segment.get(ValueLayout.JAVA_INT, Integer.BYTES);
~~~

Offset 4 points to the starting byte of the second `int` element because each `int` occupies 4 bytes.

If you want to work by element index, use **getAtIndex(layout, index)** or **setAtIndex(layout, index, value)**:

~~~java
int second = segment.getAtIndex(ValueLayout.JAVA_INT, 1);
segment.setAtIndex(ValueLayout.JAVA_INT, 1, 200);
~~~

For fixed-size data types, the conversion formula is:

\[
\text{byteOffset} = \text{index} \times \text{layout.byteSize()}
\]

Access operations still check segment bounds and layout alignment. Do not calculate offsets by element count yourself without knowing the layout's size and alignment.

## 5. Memory Address with address()

The **address()** method returns the segment address as a **long**. The meaning of this value depends on the segment type:

| Segment type | Meaning of address() |
|---|---|
| Heap segment | Logical offset within the segment's backing region; not a physical address that native code can dereference |
| Native segment | Starting address of the native memory region |
| Slice | Address of the parent segment plus the slice's starting offset |

For a root segment created from **MemorySegment.ofArray(...)**, the address is set to 0. If you create a slice starting at an 8-byte offset, the slice's logical address will be the root segment's address plus 8.

Example:

~~~java
int[] values = {10, 20, 30, 40};
MemorySegment all = MemorySegment.ofArray(values);

MemorySegment lastTwo = all.asSlice(
        2L * Integer.BYTES,
        2L * Integer.BYTES
);

System.out.println(all.address());       // 0
System.out.println(lastTwo.address());   // 8
System.out.println(lastTwo.byteSize());  // 8
~~~

The address `8` in the example is a logical offset in bytes within the array's backing region. It is **not** a physical pointer to the third element. The JVM may relocate heap objects when the Garbage Collector runs; MemorySegment abstracts away that relocation so Java code continues accessing the right memory.

For a native segment, **address()** is the actual native address. However, the address is meaningful only while the memory remains valid. Once the Arena has closed, the old address cannot be used to access the released memory.

Before interpreting an address as a native pointer, you can check **isNative()**. Do not store a native address and use it after the Arena ends; keep the segment and Arena alive throughout the entire duration of native operations.

### Do Not Confuse ofAddress() with Memory Allocation

**MemorySegment.ofAddress(long)** creates a native segment of size 0 to represent an existing address. This method does not allocate memory, does not determine the size of the pointed-to region, and does not prove that the pointer is still valid.

A segment of size 0 does not allow reading or writing data. To dereference a native address, you need reliable information about size, alignment, and lifetime. Operations that rebind bounds to a native address are restricted methods and can crash the JVM or corrupt memory if misused. Beginners should use segments allocated by an Arena rather than constructing segments from pointers of unknown origin.

## 6. Splitting Memory with asSlice()

**asSlice(offset, size)** creates a new segment representing a portion of the original segment:

- **offset** is the starting position in bytes.
- **size** is the slice size in bytes.
- A slice shares the backing memory with the original segment without copying data.
- The slice's address equals the original segment's address plus the offset.
- A slice has its own spatial bounds and inherits the scope of the original segment.
- The **asSlice(offset, size)** overload defaults the slice's alignment to 1 byte; when reading or writing types with larger alignment requirements, choose an overload with alignment or an overload accepting a **MemoryLayout**.

Example splitting a native memory region into header and payload parts:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

class SliceExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment packet = arena.allocate(64, Long.BYTES);

            MemorySegment header = packet.asSlice(0, 16, Long.BYTES);
            MemorySegment payload = packet.asSlice(16, 48, Long.BYTES);

            header.set(ValueLayout.JAVA_INT, 0, 0x1234);
            payload.set(ValueLayout.JAVA_INT, 0, 100);

            System.out.println(header.byteSize());  // 16
            System.out.println(payload.byteSize()); // 48
            System.out.println(payload.get(ValueLayout.JAVA_INT, 0)); // 100
        }
    }
}
~~~

The two slices do not create two independent memory regions. Writing through a slice modifies the corresponding memory inside the original segment.

If **offset** or **size** causes the slice to exceed the bounds of the original segment, creating the slice throws **IndexOutOfBoundsException**. If the original segment's Arena is closed, slices created from it also become inaccessible.

Slices are very useful for dividing a buffer into header, metadata, and payload; they restrict each component to the exact byte range it is allowed to use.

## 7. Alignment and ValueLayout

Size is not the only factor determining whether a read/write operation is valid. Each **ValueLayout** also describes:

- The Java type used to read or write.
- The value size in bytes.
- The byte order, such as native order or big-endian.
- The alignment required for the access address.

For example, **ValueLayout.JAVA_INT** has a size of 4 bytes and an alignment of 4 bytes. When reading an `int` from a native segment, the offset needs to satisfy that alignment.

A common point of confusion is that a heap segment created from **byte[]** has a maximum alignment of 1 byte. Therefore, accessing it with a layout requiring 4-byte alignment such as **ValueLayout.JAVA_INT** is invalid, even if the segment has enough bytes. If the data is actually an `int` array, create the segment from **int[]**. If decoding a byte format containing unaligned `int` fields, you can use **ValueLayout.JAVA_INT_UNALIGNED** when the data format permits it:

~~~java
byte[] raw = new byte[8];
MemorySegment bytes = MemorySegment.ofArray(raw);

// Use an unaligned layout because the backing memory is byte[].
bytes.set(ValueLayout.JAVA_INT_UNALIGNED, 0, 12345);

int value = bytes.get(ValueLayout.JAVA_INT_UNALIGNED, 0);
System.out.println(value); // 12345
~~~

Use unaligned layouts intentionally for packed byte data. For native data, design appropriate alignment right at allocation time so access operations are compatible with both the layout and the hardware.

## 8. Spatial Bounds, Temporal Bounds, and Thread Access

MemorySegment combines three groups of checks that help prevent memory access errors:

| Check | Meaning | Common mistake |
|---|---|---|
| Spatial bounds | Ensures the operation stays within the granted segment range | Reading/writing beyond byteSize or past a slice |
| Temporal bounds | Ensures the backing memory still exists | Using a native segment after the Arena has closed |
| Thread confinement | Ensures the current thread is allowed to access the segment | Using a confined Arena's segment from another thread |

These checks do not make all native operations completely safe. When calling a native function, ensure the native library adheres to the size, data type, alignment, and lifetime rules agreed upon with Java.

In particular, do not return a native segment outside an Arena's scope and immediately close the Arena. If an API needs to retain memory for asynchronous use, the Arena's lifetime must encompass that entire usage duration. When multi-thread access is needed, consider **Arena.ofShared()** along with application-level data synchronization.

## 9. Common Mistakes When Working with MemorySegment

| Misconception or mistake | Correct handling |
|---|---|
| Treating **byteSize()** as the number of elements | It is the total size in bytes; use a layout to convert to element indices. |
| Treating **address()** of a heap segment as a native pointer | A heap address is only a logical offset; only native segments have native memory addresses. |
| Thinking **ofArray(...)** creates a copy of the array | The segment shares memory with the backing array. |
| Thinking **asSlice(...)** allocates or copies new memory | A slice is a zero-copy view that shares backing memory and inherits scope. |
| Accessing a native segment after closing the Arena | Access only while the scope is alive; keep the Arena alive for the entire usage duration. |
| Using **JAVA_INT** on a segment from **byte[]** while ignoring alignment | Choose an appropriate backing array or an unaligned layout when the data format requires it. |
| Calling **ofAddress(...)** and assuming data can be read | The created segment has size 0; the method neither allocates nor determines bounds on its own. |
| Assuming off-heap is always faster than heap | Measure performance on real workloads; native memory carries allocation, copying, lifetime management, and native interaction overhead. |

## 10. Current API vs. Legacy FFM Examples

The FFM API was finalized in Java 22. When learning or upgrading applications, use the current components:

| Component | Role |
|---|---|
| **MemorySegment** | Describes a memory region, its size, address, and access range |
| **Arena** | Allocates and manages native memory lifetime |
| **MemoryLayout** | Describes the structure, size, and alignment of memory |
| **ValueLayout** | Describes how to read/write a typed value |
| **SegmentAllocator** | Interface for allocating segments from an Arena or another allocator |

FFM examples from incubator rounds prior to Java 22 may contain **MemoryAddress**, **ResourceScope**, **MemorySegment.allocateNative(...)**, or older memory access classes. Do not apply those examples verbatim to the current final API. Migrate to **Arena**, **MemorySegment**, **ValueLayout**, and **MemoryLayout**.

The final FFM API resides in the **java.base** module, so ordinary MemorySegment examples do not require **--enable-preview** or **--add-modules jdk.incubator.foreign**. The native access flag only relates to certain restricted methods when working with native code; creating segments and reading/writing Arena-managed segments do not themselves require enabling this flag.

## 11. Guidelines for Choosing Between Heap Segments and Native Segments

| Scenario | Option to consider |
|---|---|
| Processing data already inside a Java array | Heap segment via **MemorySegment.ofArray(...)** |
| Need to share memory directly with a native library | Native segment allocated with an Arena, matching the library's ABI conventions |
| Need clear native memory lifetime within a single operation | **Arena.ofConfined()** and try-with-resources |
| Multiple threads need to access the same native memory | **Arena.ofShared()**, accompanied by data synchronization |
| Accessing data in large files by region | Memory-mapped segment, with appropriate lifetime and write permissions |
| No evidence that native memory is needed | Prefer simple heap structures; benchmark before moving off-heap |

Do not choose native memory merely to avoid the Garbage Collector. Heap segments can still be accessed with the same API and are usually simpler in pure Java applications. Native segments are useful when interacting with native code, sharing data according to an ABI, mapping files, or controlling off-heap memory under a specific lifetime.

## Official References

- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): goals and finalization of the FFM API in JDK 22.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): segment types, address, byteSize, slicing, alignment, and bounds.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): native memory allocation, lifetime, and thread confinement.
- [MemorySegment — Java SE 22 API](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html): API at the version of introduction.
- [Memory Segments and Arenas — Java 25 Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/memory-segments-and-arenas.html): guide on heap, native memory, and Arena management.
