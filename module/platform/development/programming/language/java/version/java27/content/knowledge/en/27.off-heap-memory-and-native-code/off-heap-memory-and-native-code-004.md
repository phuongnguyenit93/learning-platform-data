# Reading and Writing Native Data and Bounds Checking

In Java 27, applications may need to read and write memory regions **outside the Java heap** to exchange data with native code, process binary structures, or reduce certain copying overheads. Unlike ordinary Java objects, native memory has lifecycles, alignment, and data-representation conventions that must be explicitly managed. Reading at the wrong offset or using memory after it has been freed can lead to severe errors when working directly with raw pointers.

The stable **Foreign Function & Memory (FFM)** API in modern Java provides types in the **java.lang.foreign** package, notably:

- **MemorySegment**: describes a memory region with bounded size and lifecycle.
- **Arena**: allocates native memory and manages when segments are invalidated/freed.
- **ValueLayout**: describes the value type, size, byte order, and alignment requirement of a read/write operation.
- **MemoryLayout**: describes the layout of a sequence of elements, a struct, or a composite of multiple fields.

This lesson belongs to the **Off-Heap Memory and Native Code** chapter of the **Java 27 and Related Knowledge** module. The focus is on **reading and writing native data and access bounds checking**, using self-contained Java 27 examples without relying on superseded incubator/preview APIs. Calling C functions via Linker and downcalls is noted only at the boundary where caution is needed, not as the primary goal.

## 1. What Is Native Memory and How Does It Differ from the Java Heap?

The Java heap holds JVM-managed objects such as **String**, **List**, **record**, or Java arrays. The garbage collector manages reclaiming heap space when objects are no longer referenced.

Native memory, in the context of this lesson, is memory outside the Java heap that an application can allocate or receive from a native library. Using native memory generally requires clarifying who owns it and when the memory region expires.

~~~text
          Java 27 Application
                   |
        +----------+----------+
        |                     |
        v                     v
  Java Heap              Native memory
  byte[], int[]          Off-heap byte region
  JVM objects            Managed via Arena
        |                     |
        v                     v
  MemorySegment.ofArray  arena.allocate(...)
        |                     |
        +----------+----------+
                   |
          MemorySegment API
          get/set/copy/slice
~~~

**MemorySegment can represent both heap and native memory**. Thus, seeing a variable of type `MemorySegment` is not enough to conclude the data resides off-heap; you must inspect how the segment was created.

| Characteristic | Heap segment | Native segment |
|---|---|---|
| Typical source | **MemorySegment.ofArray(...)** | **Arena.allocate(...)** |
| Where data resides | Inside the Java heap | Outside the Java heap |
| Lifecycle | Tied to the heap region and backing object | Governed by Arena scope or native owner |
| Accessed via FFM | Yes | Yes |
| Bounds checked | Yes | Yes |
| Subject to thread restriction | Heap segments are normally accessible from multiple threads | Depends on Arena/scope type |
| Automatically guarantees cross-thread transactions/atomicity | No | No |

Do not choose off-heap merely thinking it is "always faster." It can increase lifecycle-management, copying, alignment, and native-integration overhead. Use it when there is a clear need and measure performance on real workloads.

## 2. The Current FFM API Replaces Unsupported Memory Access Approaches

In Java 27, the primary class for memory-region operations is **java.lang.foreign.MemorySegment**. You can import:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
~~~

Example allocating and writing an integer:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

    segment.set(ValueLayout.JAVA_INT, 0, 27);

    int value = segment.get(ValueLayout.JAVA_INT, 0);
    System.out.println(value); // 27
}
~~~

Steps:

1. **Arena.ofConfined()** creates a memory manager bound to the thread creating the Arena.
2. **arena.allocate(ValueLayout.JAVA_INT)** allocates a native segment with enough space and proper alignment for one `int` per the layout.
3. **set(...)** writes the `int` at byte offset 0.
4. **get(...)** reads the `int` at byte offset 0.
5. Exiting **try-with-resources** calls **arena.close()**, invalidating segments belonging to the Arena.

This pattern requires no raw address arithmetic or pointer manipulation via non-public JVM APIs.

### Avoid Outdated Code Patterns

Do not use the **jdk.incubator.foreign** namespace as a guide for Java 27. Current FFM resides in **java.lang.foreign**. Nor is it recommended to rely on **sun.misc.Unsafe** or native address-manipulation snippets not backed by Java SE APIs just to read/write an integer.

FFM became an official API in Java 22; in Java 27, the types above do not require enabling preview merely to allocate and read/write segments. Certain restricted native-access operations around linking/addresses still have their own access rules and should not be conflated with ordinary get/set calls.

## 3. Three Layers of Protection: Space, Time, and Thread

A `MemorySegment` enforces three important groups of safety conditions:

1. **Spatial bounds:** bytes read/written must fall completely within the segment.
2. **Temporal bounds:** the segment's scope must still be alive during access.
3. **Thread confinement:** if the segment belongs to a confined Arena, only the permitted thread may access it.

~~~text
MemorySegment: 16-byte size
+------------------------------------------------+
| byte 0 ... byte 15                             |
+------------------------------------------------+
  ^                  ^                         ^
  |                  |                         |
  valid if           multi-byte access         past byte 15
  layout fits        must fit completely       is out of bounds
                     within range

Arena still open? ---- no ---> IllegalStateException
Matching thread?  ---- no ---> WrongThreadException
Valid offset?     ---- no ---> IndexOutOfBoundsException
Proper alignment? ---- no ---> IllegalArgumentException
~~~

These checks apply to **access paths through the MemorySegment API**. They do not mean passing a pointer to an arbitrary C library will make C automatically bounds-check every access or become immune to use-after-free. External native code can have bugs of its own.

## 4. Allocating the Right Size and Alignment

Common allocation forms:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment bytes = arena.allocate(16);
    MemorySegment aligned = arena.allocate(16, 8);
    MemorySegment oneInt = arena.allocate(ValueLayout.JAVA_INT);
    MemorySegment fourInts =
            arena.allocate(ValueLayout.JAVA_INT, 4);
}
~~~

Meaning:

- **allocate(16)**: allocates 16 bytes without specifying a data structure.
- **allocate(16, 8)**: allocates 16 bytes with an 8-byte alignment requirement.
- **allocate(JAVA_INT)**: takes size and alignment from the `int` layout.
- **allocate(JAVA_INT, 4)**: allocates space sufficient for four elements with the `int` layout.

Sizes are measured in **bytes**, not "object counts." When working with multiple `int` values, using the overload taking **ValueLayout** and **elementCount** prevents confusing element counts with byte counts.

### Byte Size and Alignment

~~~java
System.out.println(ValueLayout.JAVA_INT.byteSize());      // 4
System.out.println(ValueLayout.JAVA_INT.byteAlignment()); // 4
~~~

**ValueLayout.JAVA_INT** has a 4-byte size and standard Java alignment requirement. When working with a real C ABI, native type layouts and sizes must follow the environment's ABI specification; never assume every C type maps trivially to a Java type.

### Allocating by User-Supplied Element Count

When counts come from external input, cap memory consumption:

~~~java
static MemorySegment allocateInts(Arena arena, long count) {
    if (count < 0 || count > 1_000_000) {
        throw new IllegalArgumentException("Invalid element count");
    }

    return arena.allocate(ValueLayout.JAVA_INT, count);
}
~~~

**An Arena is not an application quota limiter.** Even though Java checks certain size conditions, the application must still cap oversized allocation requests, control concurrency, and handle resource failures per policy.

## 5. get() and set(): Byte Offset, Not Element Index

Basic method pair:

~~~java
int value = segment.get(ValueLayout.JAVA_INT, byteOffset);
segment.set(ValueLayout.JAVA_INT, byteOffset, value);
~~~

The second parameter is the **byte offset** relative to the start of the segment.

Example:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment =
            arena.allocate(ValueLayout.JAVA_INT, 3);

    segment.set(ValueLayout.JAVA_INT, 0, 100);
    segment.set(ValueLayout.JAVA_INT, 4, 200);
    segment.set(ValueLayout.JAVA_INT, 8, 300);

    System.out.println(segment.get(ValueLayout.JAVA_INT, 4));
    // 200
}
~~~

With a 4-byte `int`:

| Element | Byte offset | Bytes used |
|---|---|---|
| 0 | 0 | 0..3 |
| 1 | 4 | 4..7 |
| 2 | 8 | 8..11 |

**segment.get(JAVA_INT, 1)** does not mean "read the first element"; it requests reading an `int` starting at **byte offset 1**, which typically violates the alignment of `JAVA_INT`.

### Reading Other Value Types

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16, 8);

    segment.set(ValueLayout.JAVA_LONG, 0, 42L);
    segment.set(ValueLayout.JAVA_DOUBLE, 8, 3.5);

    long id = segment.get(ValueLayout.JAVA_LONG, 0);
    double rate = segment.get(ValueLayout.JAVA_DOUBLE, 8);

    System.out.println(id);   // 42
    System.out.println(rate); // 3.5
}
~~~

Choosing the right layout specifies size, carrier type, byte order, and alignment requirement. Writing one type and reading as another requires a well-defined binary representation, not ordinary numeric type casting.

## 6. getAtIndex() and setAtIndex(): Working with Value Sequences

When memory contains a sequence of elements with a uniform layout, **getAtIndex()** and **setAtIndex()** automatically compute the byte offset from the element index.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment numbers =
            arena.allocate(ValueLayout.JAVA_INT, 4);

    for (int i = 0; i < 4; i++) {
        numbers.setAtIndex(ValueLayout.JAVA_INT, i, (i + 1) * 10);
    }

    for (int i = 0; i < 4; i++) {
        System.out.println(
                numbers.getAtIndex(ValueLayout.JAVA_INT, i));
    }
}
~~~

Output:

~~~text
10
20
30
40
~~~

Here, **getAtIndex(JAVA_INT, 2)** corresponds to byte offset **2 × 4 = 8**.

If a negative index, an out-of-range index, or an offset calculation exceeds the segment range, Java signals an error through the API's bounds-checking mechanism. You do not need to take a raw native address and add **index * 4** to bypass checks.

### Distinguishing Count, byteSize, and Last Position

If four `int`s are allocated, the memory region has **16 bytes**. Valid indices are **0..3**. Index **4** is out of bounds, even though 4 looks smaller than **byteSize() = 16**.

Do not compare **index < segment.byteSize()** to validate element indices; convert according to the layout size or directly use **getAtIndex/setAtIndex** and handle exceptions appropriately.

## 7. Out-of-Bounds Checking: IndexOutOfBoundsException

A read/write operation must satisfy:

- **offset >= 0**.
- **the number of bytes accessed** must fit completely within the segment.
- No overflow may occur when computing offsets or sizes.

Example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment =
            arena.allocate(ValueLayout.JAVA_INT, 2); // 8 bytes.

    segment.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
    segment.setAtIndex(ValueLayout.JAVA_INT, 1, 20);

    try {
        segment.getAtIndex(ValueLayout.JAVA_INT, 2);
    } catch (IndexOutOfBoundsException exception) {
        System.out.println("Index out of bounds");
    }
}
~~~

Output:

~~~text
Index out of bounds
~~~

**There are no bytes allocated for a third `int`.** The API throws an exception on the access path instead of attempting to read adjacent memory.

### Proper Manual Bounds Checking

When you need a clear error message before calling FFM, you can validate the byte range:

~~~java
static void requireRange(
        MemorySegment segment, long offset, long bytes) {

    if (offset < 0
            || bytes < 0
            || bytes > segment.byteSize()
            || offset > segment.byteSize() - bytes) {
        throw new IndexOutOfBoundsException(
                "Invalid memory range");
    }
}
~~~

The key point of **offset > size - bytes** is avoiding computing **offset + bytes** directly and accidentally overflowing a `long`.

Even with manual checks, **do not bypass MemorySegment API checks**. Between validation and actual access, a scope could close or a thread could be wrong; other conditions like alignment/read-only also require enforcement.

## 8. Alignment: Why a In-Bounds Offset Can Still Be Rejected

Reading an `int` requires four contiguous bytes, yet the standard `int` layout also carries an **alignment** constraint.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment =
            arena.allocate(8, ValueLayout.JAVA_INT.byteAlignment());

    // Byte offset 1 + 4 still lies within 8 bytes,
    // but offset 1 fails JAVA_INT's 4-byte alignment.
    try {
        segment.get(ValueLayout.JAVA_INT, 1);
    } catch (IllegalArgumentException exception) {
        System.out.println("Unaligned access rejected");
    }
}
~~~

Output:

~~~text
Unaligned access rejected
~~~

This differs from **IndexOutOfBoundsException**: the data lies within byte bounds, yet the access violates alignment requirements.

### When a Binary Format Is Genuinely Unaligned

Java provides **unaligned value layouts**, such as **ValueLayout.JAVA_INT_UNALIGNED**, which have an alignment of 1.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(5);

    data.set(ValueLayout.JAVA_INT_UNALIGNED, 1, 1234);

    int value = data.get(ValueLayout.JAVA_INT_UNALIGNED, 1);
    System.out.println(value); // 1234
}
~~~

**Use unaligned layouts only when the data format genuinely demands them.** Unaligned access can impact performance or portability and should not be treated as a cure-all for offset bugs.

When designing new native structures, prefer laying out fields with proper alignment rather than choosing unaligned layouts for everything.

## 9. Byte Order: Little-Endian and Big-Endian

In binary formats, the byte ordering of multi-byte values must be explicitly defined.

- **Little-endian** places the least significant byte at the lowest address first.
- **Big-endian** places the most significant byte at the lowest address first.

Standard layouts like **ValueLayout.JAVA_INT** default to **ByteOrder.nativeOrder()**, which can vary by platform. Therefore, when reading a file format, network packet, or C struct with a specified byte order, do not implicitly rely on native order.

~~~java
import java.nio.ByteOrder;
import java.lang.foreign.ValueLayout;

ValueLayout.OfInt littleEndianInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);

ValueLayout.OfInt bigEndianInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
~~~

### Example Independent of Machine Endianness

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment data =
            arena.allocate(ValueLayout.JAVA_INT);

    ValueLayout.OfInt little =
            ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);

    data.set(little, 0, 0x01020304);

    System.out.printf("%08X%n", data.get(little, 0));
    // 01020304

    for (long i = 0; i < 4; i++) {
        System.out.printf(
                "%02X ",
                Byte.toUnsignedInt(data.get(ValueLayout.JAVA_BYTE, i)));
    }
    System.out.println();
    // 04 03 02 01
}
~~~

All byte offsets in the example are valid. The code does not assume the CPU runs in little-endian: the layout explicitly specifies how bytes are interpreted and written.

### Notes When Interoperating with External Systems

Byte order is part of the **data format contract**, not an ignorable detail. When reading/writing files or calling C libraries, verify field sizes, byte order, signedness, and padding against the protocol or ABI documentation.

## 10. Slice: Narrowing the Access Bounds of a Memory Region

**MemorySegment.asSlice(offset, size)** creates a new segment pointing to **the same memory**, while seeing only a strictly bounded sub-region.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment all =
            arena.allocate(ValueLayout.JAVA_INT, 4);

    all.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
    all.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
    all.setAtIndex(ValueLayout.JAVA_INT, 2, 30);
    all.setAtIndex(ValueLayout.JAVA_INT, 3, 40);

    MemorySegment secondHalf = all.asSlice(8, 8);

    System.out.println(
            secondHalf.getAtIndex(ValueLayout.JAVA_INT, 0)); // 30

    System.out.println(
            secondHalf.getAtIndex(ValueLayout.JAVA_INT, 1)); // 40
}
~~~

**secondHalf** has exactly 8 bytes; its offset 0 corresponds to byte offset 8 of **all**.

### A Slice Is Not a Copy

~~~java
secondHalf.setAtIndex(ValueLayout.JAVA_INT, 0, 99);

System.out.println(all.getAtIndex(ValueLayout.JAVA_INT, 2));
// 99
~~~

Because both segments reference the same memory, changes through the slice are visible through the original segment when synchronization/lifecycle conditions permit.

A slice has:

- Its own spatial bounds, smaller than or equal to the source segment.
- A lifecycle tied to the corresponding scope of the memory region.
- Associated thread/accessibility rules and read-only status.

**Do not return a slice outside the Arena's lifetime assuming it remains valid.** A slice does not independently extend native memory lifetime.

## 11. Restricting Access Bounds When Passing a Data Region to Another Component

Suppose a buffer consists of an 8-byte header and a 24-byte payload.

~~~text
Whole segment: 32 bytes
+------------------+------------------------------+
| Header (8 bytes) | Payload (24 bytes)           |
+------------------+------------------------------+
0                  8                              32
~~~

You can pass only the payload portion to a parser:

~~~java
MemorySegment whole = arena.allocate(32, 8);
MemorySegment payload = whole.asSlice(8, 24);

parsePayload(payload);
~~~

The example assumes **arena** and **parsePayload(...)** are defined within the same live scope.

Benefits of passing a slice:

- The parser receives the exact byte range it is allowed to access.
- If the parser tries to read past 24 bytes using the MemorySegment API, Java reports an error.
- No need to expose absolute offsets of the entire memory region to every processing function.
- Reduces bugs where the parser confuses header with payload.

However, **passing a slice is not equivalent to a complete security sandbox**. If the parser retains a reference to the original segment or invokes native code that does not check bounds, additional safeguards remain necessary.

## 12. Copying Data: Native-to-Native and Heap-to-Native

A memory region can be copied using **MemorySegment.copy(...)** by byte count.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment source =
            arena.allocate(ValueLayout.JAVA_INT, 3);

    source.setAtIndex(ValueLayout.JAVA_INT, 0, 7);
    source.setAtIndex(ValueLayout.JAVA_INT, 1, 8);
    source.setAtIndex(ValueLayout.JAVA_INT, 2, 9);

    MemorySegment target =
            arena.allocate(ValueLayout.JAVA_INT, 3);

    MemorySegment.copy(
            source, 0,
            target, 0,
            source.byteSize());

    System.out.println(
            target.getAtIndex(ValueLayout.JAVA_INT, 1)); // 8
}
~~~

**MemorySegment.copy** checks both source and destination bounds. If the requested copy exceeds either size, the operation throws **IndexOutOfBoundsException** per contract.

### Copying from a Java Array

~~~java
int[] values = {10, 20, 30};

MemorySegment heap = MemorySegment.ofArray(values);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeCopy =
            arena.allocate(ValueLayout.JAVA_INT, values.length);

    MemorySegment.copy(
            heap, 0,
            nativeCopy, 0,
            heap.byteSize());

    System.out.println(
            nativeCopy.getAtIndex(ValueLayout.JAVA_INT, 2)); // 30
}
~~~

**MemorySegment.ofArray(values)** does not immediately allocate a native copy; it creates a heap segment backed by the existing array. **MemorySegment.copy** is the step that transfers the contents into `nativeCopy`.

### What Does Copying Guarantee?

Byte-level copying duplicates the raw byte representation. It **does not automatically convert byte order** of multi-byte fields. When you need element-wise copying with byte-order conversion, the API provides overloads accepting source/destination value layouts. Decide clearly whether you are copying **raw bytes** or **structured values**.

## 13. Converting Native Data Back into Java Arrays

When you need to return data to Java APIs that do not use FFM, you can copy back to an array:

~~~java
int[] result;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeValues =
            arena.allocate(ValueLayout.JAVA_INT, 3);

    nativeValues.setAtIndex(ValueLayout.JAVA_INT, 0, 3);
    nativeValues.setAtIndex(ValueLayout.JAVA_INT, 1, 6);
    nativeValues.setAtIndex(ValueLayout.JAVA_INT, 2, 9);

    result = nativeValues.toArray(ValueLayout.JAVA_INT);
}

System.out.println(java.util.Arrays.toString(result));
// [3, 6, 9]
~~~

The resulting **int[]** is an independent Java array that can outlive the closed Arena. This is how you move data out of native memory when the caller needs to keep using results beyond the Arena's scope.

**Unlike slice**, **toArray(...)** creates a corresponding copy of the data; modifying the resulting array does not alter the original native region.

Watch the data volume: Java arrays have size limits and heap cost. Before converting a huge segment to an array, assess capacity and memory needs.

## 14. Read-Only Views: Preventing Writes Through a Reference

**asReadOnly()** creates a read-only view of a segment:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment writable =
            arena.allocate(ValueLayout.JAVA_INT);

    writable.set(ValueLayout.JAVA_INT, 0, 27);

    MemorySegment readOnly = writable.asReadOnly();

    System.out.println(
            readOnly.get(ValueLayout.JAVA_INT, 0)); // 27

    System.out.println(readOnly.isReadOnly()); // true

    try {
        readOnly.set(ValueLayout.JAVA_INT, 0, 99);
    } catch (IllegalArgumentException exception) {
        System.out.println("Write rejected");
    }
}
~~~

A read-only segment blocks write operations through **that view** per the FFM contract.

**Do not confuse a read-only view with an immutable snapshot.** If a writable reference to the same memory still exists, writing through the writable reference can still alter what the `readOnly` view observes. Nor does it prevent native code with independent access to that memory from modifying the data.

Use read-only views to express access intent and catch accidental writes, not as a substitute for OS-level permission enforcement.

## 15. Arena.ofConfined(): Lifecycle Bound to the Creating Thread

A confined arena is designed for cases where one thread creates, uses, and then closes native segments:

~~~java
MemorySegment escaped;

try (Arena arena = Arena.ofConfined()) {
    escaped = arena.allocate(ValueLayout.JAVA_LONG);
    escaped.set(ValueLayout.JAVA_LONG, 0, 123L);
}

try {
    escaped.get(ValueLayout.JAVA_LONG, 0);
} catch (IllegalStateException exception) {
    System.out.println("Segment scope already closed");
}
~~~

When the Arena closes, the backing memory of its segments is freed per contract, and accessing the segment through FFM fails because the scope is no longer alive.

### Avoid Returning a Segment from a Closing Arena

~~~java
// Do not use if caller needs to read the segment after the method returns:
static MemorySegment broken() {
    try (Arena arena = Arena.ofConfined()) {
        return arena.allocate(ValueLayout.JAVA_INT);
    }
}
~~~

The caller receives a segment with an already-closed scope. Instead:

- Have the **caller own the Arena** and pass it into the segment-creating method.
- Or read the data inside the Arena's scope and return an independent **int**, **record**, or **Java array**.
- Or use an explicitly closed manager object with a lifetime longer than the method if truly needed.

### Do Not Close the Arena Too Early During Native Calls

If memory is passed to a native library, it must remain valid for the entire duration the native side is permitted to use it. Do not close the Arena right after a native method returns if the library retains the pointer for later asynchronous use.

Ownership and reclamation timing must follow the native library's contract, not merely the end of a Java block.

## 16. Arena.ofShared() and Thread Restrictions

If a segment needs to be accessed from multiple threads, **Arena.ofShared()** permits eligible threads to access the memory region.

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment values =
            arena.allocate(ValueLayout.JAVA_INT, 2);

    values.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
    values.setAtIndex(ValueLayout.JAVA_INT, 1, 20);

    Thread reader = Thread.ofVirtual().start(() ->
            System.out.println(
                    values.getAtIndex(ValueLayout.JAVA_INT, 1)));

    reader.join();
}
~~~

The snippet above sits inside a method declaring or handling **InterruptedException** for **join()**. The new thread is allowed to access the segment while the shared arena remains open; the main thread calls **join()** before closing the Arena to avoid lifecycle races.

### Shared Does Not Automatically Mean Atomic

**Arena.ofShared()** relaxes thread-accessibility checks, yet it **does not** turn a read-modify-write sequence into an atomic transaction. Multiple threads modifying the same memory location can cause data races without appropriate synchronization/memory ordering.

When sharing data across multiple threads:

- Avoid overlapping writes to the same memory region without synchronization.
- Whenever possible, split the segment into **non-overlapping slices** and assign each slice to one worker.
- If atomic values are required, inspect **VarHandle** and the access modes supported by the corresponding layout.
- Clearly establish when threads complete before closing the Arena.
- Do not assume **volatile** on a variable holding a segment reference makes every byte inside the segment atomic.

### WrongThreadException with a Confined Arena

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment value =
            arena.allocate(ValueLayout.JAVA_INT);

    Thread other = Thread.ofVirtual().start(() -> {
        try {
            value.get(ValueLayout.JAVA_INT, 0);
        } catch (WrongThreadException exception) {
            System.out.println("Wrong thread");
        }
    });

    other.join();
}
~~~

**WrongThreadException** belongs to **java.lang**, so no explicit import is needed. The snippet assumes the enclosing method handles or declares **InterruptedException** for **join()**.

Key takeaway: a segment with sufficient bytes and a live Arena can still be **disallowed from access by another thread**.

## 17. Arena Types and How to Choose

| Arena Type | Lifetime | Explicit Close | Multi-Thread Access | When to Consider |
|---|---|---|---|---|
| **Arena.ofConfined()** | Bounded | Yes | No | Single-threaded processing, clear lifecycle |
| **Arena.ofShared()** | Bounded | Yes | Yes | Multiple threads concurrently needing access within a managed scope |
| **Arena.ofAuto()** | Managed by runtime/GC | No | Yes | When non-deterministic reclamation timing is acceptable |
| **Arena.global()** | Unbounded across application lifetime | No | Yes | Only when memory genuinely needs to live very long |

**Prefer an explicitly closeable Arena** when the application owns native memory and knows when work finishes.

### Notes on ofAuto() and global()

- **Arena.ofAuto()** does not let the caller choose the exact deallocation time. It does not replace try-with-resources when timely reclamation is needed.
- **Arena.global()** has an unbounded lifetime; memory allocated from the global arena is not automatically freed in the manner of confined/shared arenas during normal execution.
- Calling **close()** on an automatic or global arena does not perform a normal close and can throw **UnsupportedOperationException**.

Do not use the global arena as a way to ignore lifecycle management or hide use-after-close bugs. Misusing it can cause uncontrolled growth in native memory usage.

## 18. MemoryLayout: Describing Multi-Field Structures

In native data, a record can contain multiple fields with different sizes and alignments. **MemoryLayout** expresses the layout more clearly than scattered manual offset additions.

Example structure containing:

- A **version** field of type `int` (4 bytes).
- 4 bytes of padding so the next field is 8-byte aligned.
- A **length** field of type `long` (8 bytes).

~~~text
Offset    Size          Meaning
0         4 bytes       version
4         4 bytes       padding
8         8 bytes       length
Total     16 bytes
~~~

Declaring the layout:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemoryLayout.PathElement;
import java.lang.foreign.ValueLayout;

MemoryLayout headerLayout = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("version"),
        MemoryLayout.paddingLayout(4),
        ValueLayout.JAVA_LONG.withName("length")
);

long versionOffset =
        headerLayout.byteOffset(PathElement.groupElement("version"));

long lengthOffset =
        headerLayout.byteOffset(PathElement.groupElement("length"));
~~~

Usage:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment header = arena.allocate(headerLayout);

    header.set(ValueLayout.JAVA_INT, versionOffset, 27);
    header.set(ValueLayout.JAVA_LONG, lengthOffset, 1024L);

    System.out.println(
            header.get(ValueLayout.JAVA_INT, versionOffset)); // 27

    System.out.println(
            header.get(ValueLayout.JAVA_LONG, lengthOffset)); // 1024
}
~~~

Layouts bind field semantics to offsets. **Padding must be designed explicitly**; never assume Java automatically infers and inserts all C compiler padding in every case.

### C Struct Compatibility Must Follow the ABI

A C struct can have different sizes, alignments, or padding depending on platform/ABI/compiler. Do not assume **JAVA_LONG** always matches **C long** on every platform. If building a real native binding, use ABI information and layouts from FFM linker/canonical layouts or the corresponding C specification.

Valid Java syntax alone does not guarantee binary layout compatibility with C across operating systems.

## 19. SequenceLayout and Handling Array-Shaped Data

**MemoryLayout.sequenceLayout(count, elementLayout)** describes a sequence of uniform elements.

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.SequenceLayout;
import java.lang.foreign.ValueLayout;

SequenceLayout vectorLayout =
        MemoryLayout.sequenceLayout(4, ValueLayout.JAVA_FLOAT);
~~~

Combined with an Arena:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment vector = arena.allocate(vectorLayout);

    vector.setAtIndex(ValueLayout.JAVA_FLOAT, 0, 1.0f);
    vector.setAtIndex(ValueLayout.JAVA_FLOAT, 1, 2.0f);
    vector.setAtIndex(ValueLayout.JAVA_FLOAT, 2, 3.0f);
    vector.setAtIndex(ValueLayout.JAVA_FLOAT, 3, 4.0f);

    float sum = 0;

    for (long i = 0; i < 4; i++) {
        sum += vector.getAtIndex(ValueLayout.JAVA_FLOAT, i);
    }

    System.out.println(sum); // 10.0
}
~~~

Indices are multiplied by the element layout size. Using **arena.allocate(vectorLayout)** avoids computing `byteSize` manually from element counts for complex layouts.

When data contains multiple structs, you can combine `SequenceLayout` with `GroupLayout` and field paths; keep read/write APIs in a clean layer to minimize offset mistakes.

## 20. Never Guess Memory Region Size from a Pointer

A dangerous bug when interacting with native code is receiving a pointer and **guessing how many bytes it points to**.

In FFM, an address value read via **ValueLayout.ADDRESS** may be represented as a native `MemorySegment` **of size 0**. Knowing the address alone is insufficient to validly access the underlying data.

~~~java
// Conceptual example; do not infer size from a pointer:
// MemorySegment address = segment.get(ValueLayout.ADDRESS, offset);
// address.byteSize() may be 0.
~~~

Native size/access reinterpretation operations such as **reinterpret(...)** can be **restricted methods** and weaken segment guarantees if size/ownership metadata is untrusted. Do not use them as a "fix" for **IndexOutOfBoundsException**.

### Safety Rules When Receiving a Pointer from C

- Know exactly which library owns the memory region.
- Obtain an **explicitly stated size** or formal layout accompanying the pointer.
- Determine who is responsible for freeing it and how.
- Do not read data after the library has freed the pointer.
- Do not create a segment with a guessed size or treat an address as proof of valid memory.
- Do not read or write outside the native API contract, even if Java allows a `reinterpret` step.
- Avoid retaining pointers past the allowed duration of a callback or native call.

**MemorySegment checks bounds against the declared segment size; it cannot verify false assertions by native code about a pointer's size or lifetime.**

## 21. MemorySegment and ByteBuffer

Java still has **ByteBuffer**, where **ByteBuffer.allocateDirect(...)** creates a direct buffer. For I/O tasks, `ByteBuffer` remains an appropriate and current API.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer buffer = ByteBuffer.allocateDirect(16)
        .order(ByteOrder.LITTLE_ENDIAN);

buffer.putInt(0, 27);

System.out.println(buffer.getInt(0)); // 27
~~~

This is not a legacy API. There is no need to convert all `ByteBuffer` code to FFM simply because Java has `MemorySegment`.

### When to Use Which API?

| Need | Suitable API |
|---|---|
| Standard I/O reads/writes over channels | ByteBuffer and java.nio APIs |
| Explicit lifecycle control of native memory | MemorySegment + Arena |
| Representing C structs/unions/sequences with clear layouts | MemoryLayout |
| Enforcing temporal and thread bounds on native segments | FFM scope/Arena |
| Integrating C function calls | FFM Linker/FunctionDescriptor under native-access contract |
| Simple Java data arrays | byte[], int[], or appropriate Java objects |

A `MemorySegment` can expose a `ByteBuffer` view via **asByteBuffer()** for compatible APIs. The view can share memory, so **do not treat creating a ByteBuffer as copying** or extending the Arena's lifetime. Check and explicitly set the `ByteBuffer`'s `ByteOrder` if using it to read multi-byte values.

## 22. Off-Heap Memory Is Not Automatically Thread-Safe or Secure

Native memory may sit outside direct management by the garbage collector, but it does not exempt the application from concurrency and data-protection rules.

### Sharing Across Threads

If two workers modify a counter in a shared Arena using ordinary get/set calls:

~~~java
// Do not treat this sequence as an atomic increment:
int oldValue = segment.get(ValueLayout.JAVA_INT, 0);
segment.set(ValueLayout.JAVA_INT, 0, oldValue + 1);
~~~

Two threads can read the same old value and write back the same result, causing a **lost update**. If atomic access is needed, inspect `VarHandle` operations supported for the corresponding layout and alignment, or coordinate using application-level locks/concurrency constructs.

### Sensitive Data

Do not assume closing an Arena guarantees secret data is securely erased from all copies in memory. Compilers, operating systems, and data copying make guaranteed complete erasure complex.

When handling keys or secrets:

- Minimize lifetime and number of copies.
- Avoid logging or needlessly converting data into immutable `String`s.
- Apply data-clearing policies where appropriate and verify the properties of the actual APIs used.
- Do not portray a single **fill(0)** operation as an absolute guarantee that all copies are erased.

## 23. Common Errors and Exceptions to Recognize

| Error | Typical Situation | Resolution |
|---|---|---|
| **IndexOutOfBoundsException** | Negative offset, out-of-bounds, or reading more bytes than remaining | Use accurate byteSize, layout size, index, and range |
| **IllegalArgumentException** | Access violates alignment or writing through a read-only segment | Use proper layout/alignment, respect write permissions |
| **IllegalStateException** | Accessing segment after scope/Arena is closed | Fix ownership and lifecycle management |
| **WrongThreadException** | Disallowed thread accesses a confined segment | Keep work on owner thread or use shared arena when needed |
| **UnsupportedOperationException** | Calling an operation unsupported by the Arena/segment type | Pick the API matching capabilities; do not assume every Arena is closeable |
| **OutOfMemoryError** or resource failure | Oversized native allocation or insufficient resources | Cap inputs, total allocation volume, and concurrency |
| Incorrect data read without throwing | Confusing endianness, signedness, padding, or layout | Verify against binary/ABI contract |
| Concurrent data overwrites | Shared memory without synchronization | Use non-overlapping slices or synchronize |
| Data fails to decode across platforms | Implicit reliance on native byte order / C types | Specify formats and canonical layouts explicitly |
| Parser receives pointer without length | Cannot prove valid access range | Require accurate pointer + length + ownership |

When encountering bounds or alignment errors, **do not fix them by arbitrarily inflating sizes or reinterpreting an unverified address**. Fix the root cause in offset math or the data model.

## 24. Comprehensive Standalone Runnable Example

The following example combines:

- Allocating four `int`s in native memory.
- Reading/writing by index.
- Using a slice to restrict access.
- Attempting an out-of-bounds read and an unaligned read.
- Creating a read-only view and attempting a write.
- Copying data from a Java array into native memory.
- Reading/writing a padded struct with offsets computed from `MemoryLayout`.
- Writing a little-endian integer with an explicit layout.
- Testing access after the Arena closes.

Save as **NativeMemoryDemo.java**:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemoryLayout.PathElement;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public final class NativeMemoryDemo {
    private NativeMemoryDemo() {}

    private static final MemoryLayout HEADER =
            MemoryLayout.structLayout(
                    ValueLayout.JAVA_INT.withName("version"),
                    MemoryLayout.paddingLayout(4),
                    ValueLayout.JAVA_LONG.withName("length")
            );

    public static void main(String[] args) {
        MemorySegment escaped;

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment values =
                    arena.allocate(ValueLayout.JAVA_INT, 4);

            for (int i = 0; i < 4; i++) {
                values.setAtIndex(
                        ValueLayout.JAVA_INT, i, (i + 1) * 10);
            }

            System.out.println(
                    "third=" +
                    values.getAtIndex(ValueLayout.JAVA_INT, 2));

            // Slice covers only the last two ints.
            MemorySegment tail = values.asSlice(8, 8);

            System.out.println(
                    "tail-first=" +
                    tail.getAtIndex(ValueLayout.JAVA_INT, 0));

            try {
                tail.getAtIndex(ValueLayout.JAVA_INT, 2);
            } catch (IndexOutOfBoundsException exception) {
                System.out.println("bounds-check=PASS");
            }

            try {
                values.get(ValueLayout.JAVA_INT, 1);
            } catch (IllegalArgumentException exception) {
                System.out.println("alignment-check=PASS");
            }

            MemorySegment readOnly = values.asReadOnly();

            try {
                readOnly.set(ValueLayout.JAVA_INT, 0, 99);
            } catch (IllegalArgumentException exception) {
                System.out.println("read-only-check=PASS");
            }

            // Copy from Java heap to native memory.
            int[] source = {7, 8, 9};
            MemorySegment heap = MemorySegment.ofArray(source);
            MemorySegment nativeCopy =
                    arena.allocate(ValueLayout.JAVA_INT, source.length);

            MemorySegment.copy(
                    heap, 0, nativeCopy, 0, heap.byteSize());

            System.out.println(
                    "copy-third=" +
                    nativeCopy.getAtIndex(ValueLayout.JAVA_INT, 2));

            // Struct with explicit padding.
            long versionOffset =
                    HEADER.byteOffset(
                            PathElement.groupElement("version"));

            long lengthOffset =
                    HEADER.byteOffset(
                            PathElement.groupElement("length"));

            MemorySegment header = arena.allocate(HEADER);
            header.set(ValueLayout.JAVA_INT, versionOffset, 27);
            header.set(ValueLayout.JAVA_LONG, lengthOffset, 1024L);

            System.out.println(
                    "header-version=" +
                    header.get(ValueLayout.JAVA_INT, versionOffset));

            System.out.println(
                    "header-length=" +
                    header.get(ValueLayout.JAVA_LONG, lengthOffset));

            // Byte order independent of the host CPU.
            ValueLayout.OfInt little =
                    ValueLayout.JAVA_INT.withOrder(
                            ByteOrder.LITTLE_ENDIAN);

            MemorySegment encoded = arena.allocate(little);
            encoded.set(little, 0, 0x01020304);

            System.out.printf(
                    "encoded-int=%08X%n",
                    encoded.get(little, 0));

            escaped = values;
        }

        // Arena is closed; segment can no longer be validly accessed.
        try {
            escaped.get(ValueLayout.JAVA_INT, 0);
        } catch (IllegalStateException exception) {
            System.out.println("scope-check=PASS");
        }
    }
}
~~~

Expected output:

~~~text
third=30
tail-first=30
bounds-check=PASS
alignment-check=PASS
read-only-check=PASS
copy-third=9
header-version=27
header-length=1024
encoded-int=01020304
scope-check=PASS
~~~

### Explanation of Each Guarantee

1. **arena.allocate(JAVA_INT, 4)** allocates the exact space and alignment for four `int`s.
2. **getAtIndex(...)** uses element indices instead of manual byte offsets.
3. **tail.asSlice(...)** restricts the readable space to eight bytes; the third index on `tail` goes out of bounds.
4. **get(JAVA_INT, 1)** still lies within the original segment's size yet fails `int` alignment.
5. **asReadOnly()** disallows writes through the read-only view.
6. **MemorySegment.copy(...)** copies three `int`s from the heap segment to another native segment.
7. **HEADER.byteOffset(...)** calculates offsets by field name and layout, with explicit padding.
8. **withOrder(LITTLE_ENDIAN)** specifies the byte format when writing/reading the integer.
9. **escaped** remains a Java reference after `try` exits, but its native memory has expired; the API throws instead of continuing to read.

The program makes no C library calls and uses no unsafe pointers. It demonstrates **stable FFM memory access** and Java 27's spatial/temporal checks.

## 25. Checklist When Reading/Writing Native Memory

Before implementing an FFM operation that reads/writes native data, confirm:

1. **Is the memory on-heap or off-heap?** How was the `MemorySegment` created?
2. **Who owns the native memory?** Which component holds the Arena and close responsibility?
3. **Is the lifetime long enough?** Is any segment returned from a closing Arena?
4. **Which thread is allowed access?** Is a confined arena being accessed from another thread?
5. **Is the byte size** accurate and bounded by input validation?
6. Are offsets passed to **get/set** byte offsets rather than confused with element indices?
7. For homogeneous arrays, can **getAtIndex/setAtIndex** or `SequenceLayout` be used?
8. Do all reads/writes fit completely within **byteSize()**, including when computing element counts?
9. Does alignment match the layout and ABI? Is unaligned being used merely to ignore a bug?
10. Is byte order explicitly specified for data leaving or entering the JVM?
11. Does the structure have padding matching the binary format and target C ABI?
12. Is slice being used as a view rather than mistaken for a copy by callers?
13. Is a read-only view being mistaken for an immutable snapshot?
14. Has data needed after the Arena closes been copied to the heap or had ownership properly transferred?
15. If multi-threaded, are write regions disjoint and properly synchronized?
16. If receiving a pointer from C, have valid size, ownership, and expiration been verified?
17. Are restricted `reinterpret`/raw address operations being used merely to dodge bounds errors?
18. Is native memory usage capped, including across concurrent requests?
19. Have **out-of-bounds, unaligned, read-only, use-after-close, and wrong-thread** cases been tested?
20. Have incubator APIs and `Unsafe` been avoided where standard FFM already solves the problem?

## 26. Official API Documentation to Consult

For Java 27, consult the standard documentation for the APIs used in this lesson:

- [MemorySegment — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): get/set operations, slicing, copying, bounds, temporal scope, and thread accessibility.
- [Arena — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): allocation, ownership, confined/shared/automatic/global arenas.
- [ValueLayout — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html): size, alignment, byte order, and primitive layouts.
- [MemoryLayout — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html): sequences, groups/structs, padding, layout paths, and byte offsets.

Verify API constraints against the actual runtime and native library before deploying code to production. FFM safety guarantees have well-defined boundaries; they do not replace reviewing pointer ownership or C memory contracts.

## Conclusion

In Java 27, **MemorySegment** and **Arena** provide the standard foundation for bounds-checked reading, writing, and management of native data. **ValueLayout** clarifies size, byte order, carrier type, and alignment requirements; **MemoryLayout** helps describe multi-field structures without scattering manual offset arithmetic.

When FFM is used properly, Java enforces **spatial bounds**, **scope lifetime**, and **thread accessibility** across `MemorySegment` operations. Still, native memory requires explicitly establishing **ownership, true length, layout/ABI, synchronization, and deallocation timing**. Never inflate sizes, ignore alignment, or reinterpret an unverified pointer just to keep code running.

A sustainable rule is: **allocate by layout, access within bounds, keep data within a valid scope, and share native memory only under an explicit synchronization contract**.
