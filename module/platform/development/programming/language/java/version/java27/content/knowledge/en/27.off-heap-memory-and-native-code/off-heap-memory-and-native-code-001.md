# Foreign Function and Memory API and Use Cases in Java 27

The **Foreign Function and Memory API (FFM API)** allows a Java program to access memory regions inside or outside the Java heap and interact with functions in native libraries, such as C libraries. In Java 27, the core components reside in the **`java.lang.foreign`** package of the `java.base` module.

The FFM API has been standardized since Java 22 (JEP 454); it is a current, stable API, not an incubator or preview API requiring `--enable-preview`. However, **certain native linking/invocation operations are restricted** because they can corrupt memory or cause the JVM to crash. Ordinary memory-region operations must be distinguished from restricted native-access operations.

This lesson belongs to the **Off-Heap Memory and Native Code** chapter in the **Java 27 and Related Knowledge** track, focusing on usage conditions, core concepts, runnable Java examples, and risks that must be controlled. Only mechanisms that remain suitable for modern Java are used.

## 1. What Problems Does the FFM API Solve?

In a typical Java application, Java objects and arrays reside on the heap managed by the garbage collector (GC). However, there are situations where working directly with native memory or libraries written in C/C++ is necessary:

- Numerical, graphics, compression, database, codec, or hardware libraries that expose C-style APIs.
- Systems storing binary data with a fixed layout consisting of fields, offsets, and alignment.
- Reading large data regions mapped directly from files (*memory-mapped files*).
- Sharing native memory regions with code outside the JVM according to a clear protocol.
- Optimizing the data path between Java code and native APIs when object conversion overhead is significant.

The FFM API combines **two independent yet complementary capabilities**:

| Branch | Purpose | Representative Components |
|---|---|---|
| Foreign memory | Allocate, read, write, describe, and manage the lifecycle of memory regions | `MemorySegment`, `Arena`, `MemoryLayout`, `ValueLayout` |
| Foreign function | Look up native functions, describe ABI signatures, call from Java, or allow native code to call back into Java | `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MethodHandle` |

A program that only needs off-heap buffers can use the **memory branch** without calling any C function. Conversely, when calling a C function that accepts a pointer, both branches are usually needed to create and manage arguments in native memory.

### 1.1. FFM Does Not Mean "Disabling GC"

Native memory allocated by an `Arena` lies outside the Java heap, but the **Java objects describing those memory regions** still exist on the heap and the GC remains active. FFM does not eliminate the need for resource management; it simply shifts memory lifecycle management to a more explicit mechanism.

Reducing heap pressure in certain workloads does not mean total process memory decreases. Off-heap memory still consumes RAM/virtual memory and can cause an **operating-system-level out-of-memory** condition if the application over-allocates.

### 1.2. Overview Diagram

~~~text
          Java 27 Application
                  |
             java.lang.foreign
                  |
        +---------+----------+
        |                    |
   Foreign memory      Foreign function
        |                    |
     Arena                Linker
        |                    |
   MemorySegment       SymbolLookup
        |                    |
   MemoryLayout        FunctionDescriptor
        |                    |
   read / write bytes  MethodHandle downcall
        |                    |
        +----------+---------+
                   |
             Native memory
              / C library
~~~

## 2. On-Heap, Off-Heap, and Memory-Mapped Memory

Before using FFM, it is necessary to distinguish where data is stored.

| Type | Example | Who Manages the Lifecycle? | Suitable Use Cases |
|---|---|---|---|
| On-heap | `byte[]`, `int[]`, ordinary objects | JVM/GC | Most business data |
| Heap-backed MemorySegment | `MemorySegment.ofArray(array)` | Java array kept alive by scope | Accessing Java data via the segment API |
| Off-heap MemorySegment | `Arena.ofConfined().allocate(...)` | Arena and lifecycle defined by the application | Native buffers, interacting with C APIs |
| Memory-mapped segment | `FileChannel.map(..., arena)` | File mapping bound to the arena's scope | Large binary files, random access |
| Direct ByteBuffer | `ByteBuffer.allocateDirect(...)` | Direct buffer management mechanism | NIO/I/O and existing APIs using ByteBuffer |

**MemorySegment is an access model**, not synonymous with always being off-heap. A `MemorySegment` can point to an array on the heap or a native region outside the heap. Access characteristics and native interoperability depend on the segment's creation source.

### 2.1. Why Not Just Use byte[] or ByteBuffer?

Java arrays are simple, safe, and usually the best choice if the data only serves Java code.

`ByteBuffer` remains a current API and fits many NIO libraries. FFM is more useful when you need to:

- Describe a complex data structure using `MemoryLayout`.
- Control when native memory is reclaimed using `Arena`.
- Interact with pointers and C functions using `Linker`.
- Access the same kind of data through heap/native segments with a uniform API.
- Use native pointers or callbacks with a clear contract.

Do not convert every `byte[]` to off-heap merely assuming native code is always faster. First measure and evaluate allocation, copying, bounds checking, cleanup, and complexity costs.

## 3. Core Types in java.lang.foreign

| API | Function |
|---|---|
| `Arena` | Allocates native memory, controls lifetime scope and thread ownership |
| `MemorySegment` | Represents a contiguous region of bytes, supporting read/write, slicing, copying, comparison |
| `MemorySegment.Scope` | Describes lifetime/accessibility according to scope |
| `MemoryLayout` | Describes size, alignment, and structure of a memory region |
| `ValueLayout` | Describes a single value such as int, long, float, address |
| `SequenceLayout` | Multiple elements of the same layout |
| `StructLayout`, `UnionLayout` | Composite descriptions of struct and union types |
| `PaddingLayout` | Describes padding space, typically used to ensure alignment |
| `AddressLayout` | Describes a native address/pointer value |
| `Linker` | Converts a native function signature into a method handle (downcall) or upcall stub |
| `SymbolLookup` | Finds the address of a function or variable exported by a library |
| `FunctionDescriptor` | Describes parameters and return type of a function according to the ABI |
| `MethodHandle` | Represents a function invocation; belongs to `java.lang.invoke` |

FFM does not require an external dependency to use the core APIs. For modular Java applications, `java.lang.foreign` resides in `java.base`, so no separate `requires` directive is needed for FFM.

## 4. First Example: Allocating and Accessing an Off-Heap int Array

This is a **complete runnable** example using only the foreign memory branch, without needing to load a native library or make a downcall.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class OffHeapIntegers {
    public static void main(String[] args) {
        int count = 10;
        long bytes = Math.multiplyExact(
                (long) count,
                ValueLayout.JAVA_INT.byteSize()
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment numbers = arena.allocate(
                    bytes,
                    ValueLayout.JAVA_INT.byteAlignment()
            );

            for (int i = 0; i < count; i++) {
                numbers.setAtIndex(ValueLayout.JAVA_INT, i, i * 10);
            }

            long sum = 0;
            for (int i = 0; i < count; i++) {
                sum += numbers.getAtIndex(ValueLayout.JAVA_INT, i);
            }

            System.out.println("Byte count = " + numbers.byteSize());
            System.out.println("Sum = " + sum);
        } // Arena closes and native memory is freed.
    }
}
~~~

Output:

~~~text
Byte count = 40
Sum = 450
~~~

Explanation:

1. `ValueLayout.JAVA_INT.byteSize()` is 4 bytes; ten integers use 40 bytes.
2. `Math.multiplyExact` helps detect integer overflow in size calculations instead of silently allocating the wrong size.
3. `Arena.ofConfined()` creates a scope owned by the current thread.
4. `arena.allocate(bytes, alignment)` returns a native segment aligned to the requested layout.
5. `setAtIndex` and `getAtIndex` use **element indices**, not byte offsets.
6. Upon exiting try-with-resources, the arena closes and any segment managed by the arena can no longer be validly accessed.

### 4.1. Compile/Run Commands

~~~shell
javac --release 27 -encoding UTF-8 OffHeapIntegers.java
java OffHeapIntegers
~~~

This example does not call restricted native methods, so **`--enable-native-access` is not required** merely to allocate and access off-heap segments via `Arena`.

**Note:** If you are using a JDK earlier than 27 to run standalone tests, choose `--release` matching your actual JDK. Stable FFM APIs have been available since Java 22.

## 5. Arena: Lifecycle Owner of Native Memory

`Arena` combines two responsibilities: **allocating** and **keeping memory valid within a defined lifetime scope**. Four important arena types in Java 27:

| Arena Type | Can Be Closed Manually? | Concurrent Multi-Thread Access? | Lifecycle |
|---|---|---|---|
| `Arena.ofConfined()` | Yes | No, owner thread only | Until closed by owner |
| `Arena.ofShared()` | Yes | Yes | Until closed after access completes |
| `Arena.ofAuto()` | No | Yes | Managed by GC, indeterminate reclamation time |
| `Arena.global()` | No | Yes | Lives for the lifetime of the process |

### 5.1. Confined Arena: Preferred for Local Work

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 42);
}
// Memory has been freed; do not use segment anymore.
~~~

Advantages:

- Clear lifecycle.
- Works with try-with-resources.
- No cross-thread access contention.
- Easy-to-reason-about reclamation timing.

This is usually the right starting point when a single-threaded task needs a temporary native buffer.

### 5.2. Shared Arena: Usable Across Threads, but Does Not Automatically Synchronize Data

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class SharedArenaExample {
    public static void main(String[] args)
            throws InterruptedException {

        try (Arena arena = Arena.ofShared()) {
            MemorySegment segment = arena.allocate(
                    ValueLayout.JAVA_LONG
            );

            Thread writer = Thread.ofPlatform().start(() ->
                    segment.set(ValueLayout.JAVA_LONG, 0, 123L)
            );

            // join establishes completion order/visibility for this example.
            writer.join();

            System.out.println(
                    segment.get(ValueLayout.JAVA_LONG, 0)
            ); // 123
        }
    }
}
~~~

A shared arena allows different threads to access a segment and can be closed from any thread, but it **does not automatically provide mutual exclusion or order competing reads/writes**.

If two threads perform read-modify-write on the same location, you must design appropriate memory ordering/atomicity, such as using a `VarHandle` with suitable access modes, locks, or data partitioning. With native memory, you must also observe the memory-ordering requirements of native libraries; typically, the Java Memory Model for heap data does not automatically guarantee all interactions with C code.

### 5.3. Automatic Arena: GC-Managed, Without Deterministic Release Time

~~~java
MemorySegment segment = Arena.ofAuto().allocate(4096);
segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 7);
~~~

An automatic arena can be reclaimed after the arena and its associated segments become unreachable. **Do not rely on a specific GC timing** to decide when memory has been released.

Because it cannot be closed manually, an automatic arena is unsuitable if you must guarantee immediate release at the end of a request or transaction.

### 5.4. Global Arena: Do Not Use for Unbounded Repeated Allocations

~~~java
MemorySegment segment = Arena.global().allocate(256);
~~~

Memory allocated through the global arena **is not freed by closing the arena** and persists for the lifetime of the process. It is only suitable for resources that need to exist for the entire program with a controlled size.

**Do not use the global arena as the default allocator for every HTTP request**, as native memory will accumulate over time.

## 6. Three Access Guarantees: Bounds, Lifetime, and Confinement

FFM protects direct Java operations through `MemorySegment` with these checks:

1. **Spatial safety (bounds):** the offset or access length must not exceed the segment's range.
2. **Temporal safety (lifetime):** memory must not be accessed after the scope has closed.
3. **Thread confinement:** a segment belonging to a confined arena only permits the owner thread to access it.

### 6.1. Out-of-Bounds Access

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(4);

    segment.set(ValueLayout.JAVA_INT, 0, 42);

    // The following operation exceeds the segment size:
    // segment.get(ValueLayout.JAVA_INT, 4);
    // -> IndexOutOfBoundsException
}
~~~

An `int` requires 4 bytes. For a 4-byte segment, offset 0 is valid; offset 4 would attempt to read bytes outside the `[0, 4)` range.

### 6.2. Use-After-Close Is Prevented at the MemorySegment Layer

~~~java
MemorySegment segment;

try (Arena arena = Arena.ofConfined()) {
    segment = arena.allocate(ValueLayout.JAVA_INT);
    segment.set(ValueLayout.JAVA_INT, 0, 42);
}

try {
    segment.get(ValueLayout.JAVA_INT, 0);
    throw new AssertionError("Must not access after close");
} catch (IllegalStateException expected) {
    System.out.println("Segment lifetime has ended");
}
~~~

This check applies to valid Java segment operations. It **does not guarantee that a native library will respect** the length or lifetime of a pointer handed to it.

### 6.3. Wrong-Thread Access

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(8);

    Thread other = Thread.ofPlatform().start(() -> {
        try {
            segment.get(ValueLayout.JAVA_LONG, 0);
        } catch (java.lang.WrongThreadException expected) {
            System.out.println("Wrong owner thread");
        }
    });

    other.join();
}
~~~

This example must be placed inside a method that can declare `throws InterruptedException`. When another thread accesses a segment belonging to a confined arena, the API checks and can throw `WrongThreadException`.

**Safety boundary:** once native memory has been handed to a C function, C code can corrupt pointers, go out of bounds, write into freed memory, or crash the JVM. Therefore, FFM improves safety at the Java boundary but **does not make native code memory-safe**.

## 7. ValueLayout: Reading, Writing, Alignment, and Byte Order

`ValueLayout` describes a value's type, size, alignment, and byte order. Examples:

| Layout | Java Carrier | Byte Count |
|---|---|---|
| `JAVA_BYTE` | `byte` | 1 |
| `JAVA_SHORT` | `short` | 2 |
| `JAVA_INT` | `int` | 4 |
| `JAVA_LONG` | `long` | 8 |
| `JAVA_FLOAT` | `float` | 4 |
| `JAVA_DOUBLE` | `double` | 8 |
| `ADDRESS` | `MemorySegment` | Architecture-dependent, typically 8 on 64-bit |

Java layout constants use the platform's **native byte order**. Do not assume every file or network protocol uses the same byte order as the machine.

### 7.1. Distinguishing Byte Offset from Index

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment numbers =
            arena.allocate(ValueLayout.JAVA_INT, 3);

    numbers.setAtIndex(ValueLayout.JAVA_INT, 0, 100);
    numbers.setAtIndex(ValueLayout.JAVA_INT, 1, 200);
    numbers.setAtIndex(ValueLayout.JAVA_INT, 2, 300);

    int a = numbers.getAtIndex(ValueLayout.JAVA_INT, 1); // 200
    int b = numbers.get(ValueLayout.JAVA_INT, 4);        // 200

    System.out.println(a == b); // true
}
~~~

`getAtIndex(..., 1)` accesses the second element; `get(..., 4)` accesses byte offset 4. Confusing the two coordinate systems causes data errors or out-of-bounds access.

### 7.2. Choosing Explicit Byte Order for Binary Formats

~~~java
import java.nio.ByteOrder;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment packet = arena.allocate(4);

    ValueLayout.OfInt bigEndian =
            ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

    packet.set(bigEndian, 0, 0x01020304);

    for (int i = 0; i < 4; i++) {
        int value = Byte.toUnsignedInt(
                packet.get(ValueLayout.JAVA_BYTE, i)
        );
        System.out.printf("%02x ", value);
    }
    System.out.println();
    // 01 02 03 04
}
~~~

For network protocols, file metadata, or devices, **endianness must follow the data specification**, not the host machine.

### 7.3. Alignment Is Not Cosmetic

`ValueLayout.JAVA_INT` has a 4-byte alignment. An int access at an address/offset that does not satisfy alignment may be rejected directly by the Java API. When wire data is intentionally packed unaligned, you can use `JAVA_INT_UNALIGNED` or an appropriately configured layout, but you need to understand performance and architecture constraints.

Do not arbitrarily lower alignment for a C struct just to make the code run; you must follow the exact ABI of the native library.

## 8. MemoryLayout: Describing Arrays, Structs, and Padding

A `MemoryLayout` specifies how fields are arranged in memory. This is especially useful when exchanging fixed binary structures or mapping C structs.

### 8.1. SequenceLayout for Homogeneous Arrays

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SequenceLayout;
import java.lang.foreign.ValueLayout;

public class SequenceLayoutDemo {
    public static void main(String[] args) {
        SequenceLayout layout = MemoryLayout.sequenceLayout(
                4, ValueLayout.JAVA_INT
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment values = arena.allocate(layout);

            for (int i = 0; i < 4; i++) {
                values.setAtIndex(ValueLayout.JAVA_INT, i, i + 1);
            }

            System.out.println(layout.byteSize()); // 16
            System.out.println(
                    values.getAtIndex(ValueLayout.JAVA_INT, 3)
            ); // 4
        }
    }
}
~~~

### 8.2. StructLayout and Padding

Consider a C struct on an **ABI where sizeof(int) = 4 and alignof(int) = 4**:

~~~c
struct Record {
    char kind;
    int value;
};
~~~

A common layout for this ABI is:

~~~text
Offset  Size  Field
0       1     kind
1       3     padding
4       4     value
Total   8 bytes
~~~

In Java:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

public class StructLayoutDemo {
    public static void main(String[] args) {
        StructLayout recordLayout = MemoryLayout.structLayout(
                ValueLayout.JAVA_BYTE.withName("kind"),
                MemoryLayout.paddingLayout(3),
                ValueLayout.JAVA_INT.withName("value")
        );

        long valueOffset = recordLayout.byteOffset(
                groupElement("value")
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment record = arena.allocate(recordLayout);

            record.set(ValueLayout.JAVA_BYTE, 0, (byte) 1);
            record.set(ValueLayout.JAVA_INT, valueOffset, 1200);

            System.out.println(recordLayout.byteSize()); // 8
            System.out.println(valueOffset);             // 4
            System.out.println(
                    record.get(ValueLayout.JAVA_INT, valueOffset)
            ); // 1200
        }
    }
}
~~~

**Not all C ABIs have the same padding.** On another platform, struct alignment may change. When working with an actual C library, the layout must precisely match the library's compiler, ABI, architecture, packing, and data types.

Do not guess based on Java primitive sizes if a C struct uses types like `long`, `size_t`, bitfields, packed structs, or unions.

### 8.3. Layout Paths and VarHandle

`MemoryLayout` allows finding offsets and creating a `VarHandle` to manipulate a field by name:

~~~java
var valueHandle = recordLayout.varHandle(
        groupElement("value")
);

valueHandle.set(record, 0L, 500);
int result = (int) valueHandle.get(record, 0L);
System.out.println(result); // 500
~~~

This snippet uses the `recordLayout` and `record` variables from the previous example while the arena is still alive. `0L` is the base offset of the struct. For nested layouts or sequence layouts, the VarHandle's coordinates may include additional indices; inspect the method type and layout path instead of guessing argument order.

## 9. MemorySegment Slices, Copies, and Views

Segment operations let you work with a portion of memory without necessarily creating another native allocation.

### 9.1. asSlice Creates a View, Not Separate Memory Ownership

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16);

    MemorySegment firstHalf = segment.asSlice(0, 8);
    MemorySegment secondHalf = segment.asSlice(8, 8);

    firstHalf.set(ValueLayout.JAVA_LONG, 0, 10L);
    secondHalf.set(ValueLayout.JAVA_LONG, 0, 20L);

    System.out.println(
            segment.get(ValueLayout.JAVA_LONG, 8)
    ); // 20
}
~~~

A slice shares the backing region and scope with the original segment. If the arena closes, **the slice also becomes invalid**. Do not return a slice from a method whose arena is closed at the end of the method and expect the caller to still access it.

### 9.2. Copying Data Between Segments

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment source = arena.allocate(8);
    MemorySegment target = arena.allocate(8);

    source.set(ValueLayout.JAVA_LONG, 0, 12345L);

    MemorySegment.copy(source, 0, target, 0, 8);

    System.out.println(
            target.get(ValueLayout.JAVA_LONG, 0)
    ); // 12345
}
~~~

`MemorySegment.copy` requires both source and target to be valid, within bounds, and free of thread-confinement violations. Copying bytes does not automatically resolve **data races** if another thread concurrently modifies the data.

### 9.3. Heap Segments Do Not Necessarily Copy Arrays

~~~java
int[] values = {10, 20, 30};
MemorySegment heapSegment = MemorySegment.ofArray(values);

heapSegment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

System.out.println(values[1]); // 99
~~~

This segment is a **view over the Java array**, not a newly allocated native buffer. Modifications through the segment affect the array and vice versa.

### 9.4. Interoperating with ByteBuffer

FFM provides `MemorySegment.ofBuffer(buffer)` and `segment.asByteBuffer()` to integrate with NIO-based code. However, note:

- A segment derived from a `ByteBuffer` can be heap or native depending on the backing buffer.
- A segment created from a buffer respects its `position`/`limit` at the time of creation.
- When creating a ByteBuffer view from a segment, the segment's lifetime still matters; do not access the buffer after the arena closes.
- Avoid assuming every segment can be represented as a ByteBuffer if its size exceeds the ByteBuffer API's limit.

## 10. Memory-Mapped Files: Mapping File Data into a Segment

In applications that parse binary files, reading via `Files.readAllBytes(...)` may be unsuitable if the file is very large. Java 27 supports mapping a portion of a file into a `MemorySegment` via `FileChannel.map(..., Arena)`.

This **standalone runnable** example maps a small file to demonstrate the syntax:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class MappedFileDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("ffm-demo-", ".bin");

        try {
            Files.write(file, new byte[] {
                    1, 2, 3, 4, 5, 6, 7, 8
            });

            try (FileChannel channel = FileChannel.open(
                        file, StandardOpenOption.READ);
                 Arena arena = Arena.ofConfined()) {

                MemorySegment mapped = channel.map(
                        FileChannel.MapMode.READ_ONLY,
                        0,
                        channel.size(),
                        arena
                );

                int first = Byte.toUnsignedInt(
                        mapped.get(ValueLayout.JAVA_BYTE, 0)
                );

                int last = Byte.toUnsignedInt(
                        mapped.get(ValueLayout.JAVA_BYTE, 7)
                );

                System.out.println("First = " + first);
                System.out.println("Last  = " + last);
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Output:

~~~text
First = 1
Last  = 8
~~~

File mapping lets you access a data region like memory; the operating system can page data into RAM on demand. **It does not mean all data is preloaded or that no I/O occurs.**

### 10.1. When Should File Mapping Be Used?

Worth considering when:

- The file is very large and random access to records by offset is needed.
- There are multiple read passes over the same data region.
- You want to read binary headers/indices/records without building an overly complex buffering layer.

Not necessarily suitable when:

- Only doing a single sequential read on a small file.
- Data comes from a network stream rather than a file.
- Complex transaction/locking logic is required that file mapping does not provide.
- The file may be concurrently modified or truncated by another process.

If the mapping is writable, you must understand `force()`, flushing, durability, scope closing time, and consistency with changes from other processes. Memory mapping does not automatically turn updates into transactions.

### 10.2. Lifecycle Rules

A mapped segment is tied to the arena passed into `FileChannel.map(...)`. When the arena closes, the associated mapping is no longer valid for Java access. Do not keep segment references to use after closing.

Coordinate the lifecycle with file handles, OS resources, and threads accessing the segment. Files can be shrunk or modified outside the JVM; FFM bounds checks are not a file-locking mechanism for the application.

## 11. Calling Native Functions from Java: Downcall

A **downcall** is a call from Java to a function in a native library.

Steps:

1. Obtain a `Linker` for the platform ABI.
2. Look up the symbol using `SymbolLookup`.
3. Specify the exact C function signature via `FunctionDescriptor`.
4. Create a `MethodHandle` using `Linker.downcallHandle(...)`.
5. Prepare native arguments, typically as `MemorySegment`.
6. Invoke the `MethodHandle` with the corresponding Java carriers.
7. Release resources according to the arena's lifecycle and the C library's contract.

~~~text
Java method
   |
   v
SymbolLookup.find("function_name")
   |
   v
FunctionDescriptor [return layout, arguments]
   |
   v
Linker.downcallHandle(...)
   |
   v
MethodHandle.invokeExact(...)
   |
   v
C ABI / native function
~~~

### 11.1. FunctionDescriptor Describes Native Types, Not Just Java Types

The C function:

~~~c
size_t strlen(const char *s);
~~~

has one pointer parameter and returns `size_t`. To create a downcall, you must describe the **ABI type** of `size_t` and of the pointer. On common 64-bit ABIs, `size_t` corresponds to a 64-bit value, and a pointer uses `ValueLayout.ADDRESS`.

Crucial point: **C `long` is not always the same size as Java `long`**. For example, on 64-bit Windows, `long` in the common data model is 32 bits, whereas Java `long` is 64 bits. Do not map every C `long` to `ValueLayout.JAVA_LONG` just because the names match.

`Linker.canonicalLayouts()` provides layouts corresponding to common C types for the current ABI, such as `size_t`, `long`, and `int`. Use ABI metadata instead of guessing when building portable library bindings.

## 12. Complete Example: Calling C strlen from Java 27

The following example applies to **64-bit platforms where the `strlen` function appears in the native linker's default symbol lookup**. This is a downcall illustration similar to the JDK documentation example; symbol availability and ABI details still depend on the OS/JDK.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class NativeStrlenDemo {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        SymbolLookup symbols = linker.defaultLookup();
        MemorySegment function = symbols.findOrThrow("strlen");

        // Illustrative signature for a 64-bit ABI:
        // size_t strlen(const char *text);
        FunctionDescriptor signature = FunctionDescriptor.of(
                ValueLayout.JAVA_LONG,
                ValueLayout.ADDRESS
        );

        MethodHandle strlen = linker.downcallHandle(
                function,
                signature
        );

        try (Arena arena = Arena.ofConfined()) {
            // UTF-8 and NUL terminator byte.
            MemorySegment text = arena.allocateFrom("Hello FFM");

            long length = (long) strlen.invokeExact(text);

            System.out.println("Byte count = " + length);
        }
    }
}
~~~

Expected output on a matching platform:

~~~text
Byte count = 9
~~~

Explanation:

- `Linker.nativeLinker()` uses the system's native ABI.
- `defaultLookup()` searches in a common set of libraries exposed by the linker, without guaranteeing every symbol appears on every OS.
- `findOrThrow("strlen")` returns a **symbol address** as a segment; if not found, it throws an exception.
- `FunctionDescriptor.of(JAVA_LONG, ADDRESS)` describes a 64-bit return type and a pointer parameter in the illustrated ABI.
- `downcallHandle` creates a method handle that invokes the native function; this is a **restricted method**.
- `arena.allocateFrom("Hello FFM")` creates a UTF-8 null-terminated C string.
- `invokeExact(text)` calls the native function with the exact signature, returning a Java `long`.

**Unicode note:** `strlen` counts **bytes before NUL**, not code points or Java characters. If you pass a UTF-8 Vietnamese string, the byte count can exceed `String.length()`. If a Java string contains an embedded NUL character, C `strlen` only sees the portion before the first NUL byte.

### 12.1. Compiling and Running with Native Access Permission

~~~shell
javac --release 27 -encoding UTF-8 NativeStrlenDemo.java

java --enable-native-access=ALL-UNNAMED NativeStrlenDemo
~~~

`ALL-UNNAMED` allows classes running on the **class path** to call restricted native methods. When deploying an application as a named module, grant narrower permission by module name:

~~~shell
java --enable-native-access=com.example.ffi --module-path mods --module com.example.ffi/com.example.ffi.Main
~~~

The module command illustrates syntax for an already packaged modular application; it does not directly use the `NativeStrlenDemo` class in the default package.

**`--enable-preview` is not needed to use the stable FFM API.** Native access permission and enabling preview are two completely different mechanisms.

### 12.2. Difference Between Byte Count and Character Count

~~~java
String text = "Việt Nam";

int javaUnits = text.length();
int utf8Bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8
).length;

System.out.println(javaUnits);
System.out.println(utf8Bytes);
~~~

The number of UTF-16 code units and UTF-8 bytes can differ. Applications passing strings to C must follow the **encoding and string representation required by the native API**: not every C library accepts null-terminated UTF-8.

## 13. Portability: ABI and Symbols Must Match the Platform

A native binding might run on Linux x64 yet fail on Windows x64 or ARM64 if:

- Library names and loading rules differ.
- Symbol names change or the library does not export the symbol.
- C types `long`, `size_t`, and `wchar_t` have different sizes.
- Structs have different padding, bitfields, or alignment.
- Calling conventions, variadic arguments, or C++ name mangling differ.
- The native library was compiled with an incompatible compiler/runtime.

### 13.1. Inspecting Canonical Layouts via the Linker

~~~java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.util.Map;

public class NativeLayoutInfo {
    public static void main(String[] args) {
        Linker linker = Linker.nativeLinker();

        Map<String, MemoryLayout> layouts =
                linker.canonicalLayouts();

        System.out.println("size_t = "
                + layouts.get("size_t"));
        System.out.println("long = "
                + layouts.get("long"));
        System.out.println("int = "
                + layouts.get("int"));
    }
}
~~~

When building a `FunctionDescriptor`, use layouts with the correct Java carriers for the ABI. `MethodHandle.invokeExact` checks the **exact method type**; if carriers do not match, you may get `WrongMethodTypeException` or handle creation errors.

For complex C libraries, do not write all bindings by hand just by skimming headers. Verify the exact header version, ABI, macros, struct layouts, and actual symbols.

### 13.2. Library Lookup by Name or Path

~~~java
try (Arena arena = Arena.ofConfined()) {
    SymbolLookup lookup = SymbolLookup.libraryLookup(
            "example-native-library",
            arena
    );

    MemorySegment address =
            lookup.findOrThrow("example_function");

    // An accurate FunctionDescriptor is needed before downcall.
}
~~~

This is an API illustration snippet: the library name and symbol are placeholders only. `libraryLookup` is a **restricted method**; how the library name is resolved depends on the OS/JDK. Do not let untrusted input directly control the name/path of the library to be loaded.

Another overload accepts a `Path` pointing to a specific library file; if used, verify the library's source path, signature/checksum, file permissions, and compatible architecture.

### 13.3. defaultLookup, libraryLookup, and loaderLookup Differ

| Lookup | Symbol Source |
|---|---|
| `linker.defaultLookup()` | Set of common native libraries exposed by the linker |
| `SymbolLookup.libraryLookup(name/path, arena)` | Specified library, loaded and bound in lifetime to the arena |
| `SymbolLookup.loaderLookup()` | Libraries loaded via JNI and associated with the caller's class loader |

Do not assume a library loaded via `libraryLookup` will automatically appear in `loaderLookup`. `libraryLookup` and `loaderLookup` have different scopes and lifecycles.

## 14. Restricted Methods and --enable-native-access

Certain FFM operations can compromise JVM integrity if the caller supplies incorrect information. Therefore, Java 27 enforces a **restricted native access** mechanism for critical methods.

Examples:

- `Linker.downcallHandle(...)`: creates an entry point to call a native function.
- `Linker.upcallStub(...)`: creates a callback function pointer for native code to call Java.
- `SymbolLookup.libraryLookup(...)`: loads a native library.
- `MemorySegment.reinterpret(...)`: changes how a pointer's bounds/lifetime are interpreted.
- `AddressLayout.withTargetLayout(...)`: allows dereferencing a pointer according to a target layout.
- `System.load(...)` and `System.loadLibrary(...)` are also subject to the native access control mechanism.

By contrast, ordinary operations such as `Arena.ofConfined()`, `arena.allocate(...)`, `MemorySegment.get(...)`, `set(...)`, and `asSlice(...)` **do not require enabling native access merely to use them**.

### 14.1. Granting Permission Deliberately

Program on the class path:

~~~shell
java --enable-native-access=ALL-UNNAMED NativeStrlenDemo
~~~

Named module:

~~~shell
java --enable-native-access=com.example.ffi --module-path mods --module com.example.ffi
~~~

Prefer granting permission to **specific modules** rather than `ALL-UNNAMED` whenever possible. This is a trust boundary: FFM restricted methods allow interacting with native code outside Java's normal safety guarantees.

### 14.2. Behavior When Permission Is Not Granted

Java SE 27 documentation describes `--illegal-native-access` with these modes:

| Value | Behavior |
|---|---|
| `allow` | Permits ungranted operations without warning |
| `warn` | Permits but warns; the documented default mode in Java 27 |
| `deny` | Disallows the operation; may throw `IllegalCallerException` |

`deny` is planned to become the default in a future JDK release. **Do not write applications assuming that a warning means the operation will always remain permitted.** In builds and deployments, explicitly grant native access to code that truly needs it, and test with:

~~~shell
java --illegal-native-access=deny --enable-native-access=ALL-UNNAMED NativeStrlenDemo
~~~

This checks whether the application has listed all code areas needing native access, not a recommendation to enable `ALL-UNNAMED` for every application.

### 14.3. Granting Permission Does Not Make Native Code Safe

`--enable-native-access` is **permission to use risky capabilities**, not a memory-protection mode. When a C library receives an invalid pointer, writes out of bounds, or uses the wrong ABI, the application can still:

- Crash the entire JVM.
- Corrupt the native heap or process data.
- Execute unintended behavior.
- Leak addresses/buffers containing sensitive data.

Only load libraries from trusted sources with proper release/verification processes. For untrusted native code, process isolation can be a stronger safeguard than relying solely on checks within one JVM.

## 15. Upcall: Allowing Native Code to Call Back into Java

An **upcall** is the reverse direction of a downcall: native code receives a function pointer pointing to Java code via an **upcall stub** created by `Linker`.

~~~text
                   Downcall
Java --------------------------------> Native function
Java <-------------------------------- Native callback
                   Upcall
~~~

Scenarios:

- A C library supports a callback to process each record.
- A native function accepts a comparator such as `qsort`.
- A native API reports progress or events back to Java.

### 15.1. Creating a Stub for a Comparator Function

Conceptual example illustrating the signature:

~~~c
int compare(const int *left, const int *right);
~~~

Java can create a callback with a compatible `MethodHandle` and `FunctionDescriptor`. This example only **creates the stub**, without assuming any library has invoked it:

~~~java
import java.lang.foreign.AddressLayout;
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class NativeCallbackExample {
    public static int compare(
            MemorySegment left, MemorySegment right) {

        int a = left.get(ValueLayout.JAVA_INT, 0);
        int b = right.get(ValueLayout.JAVA_INT, 0);

        return Integer.compare(a, b);
    }

    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        MethodHandle comparator =
                MethodHandles.lookup().findStatic(
                        NativeCallbackExample.class,
                        "compare",
                        MethodType.methodType(
                                int.class,
                                MemorySegment.class,
                                MemorySegment.class
                        )
                );

        AddressLayout intPointer =
                ValueLayout.ADDRESS.withTargetLayout(
                        ValueLayout.JAVA_INT
                );

        FunctionDescriptor callbackDescriptor =
                FunctionDescriptor.of(
                        ValueLayout.JAVA_INT,
                        intPointer,
                        intPointer
                );

        try (Arena arena = Arena.ofShared()) {
            MemorySegment callbackPointer =
                    linker.upcallStub(
                            comparator, callbackDescriptor, arena
                    );

            System.out.println(
                    "Callback address: "
                    + callbackPointer.address()
            );

            // In practice, callbackPointer would be passed to a C function.
            // Do not let native code retain the pointer after the arena closes.
        }
    }
}
~~~

Running requires native access permission because `upcallStub` and `withTargetLayout` are restricted:

~~~shell
javac --release 27 -encoding UTF-8 NativeCallbackExample.java
java --enable-native-access=ALL-UNNAMED NativeCallbackExample
~~~

Critical caveats:

- You must use the **exact ABI** and descriptor for the callback.
- An upcall can be executed by a thread created by the native library; a shared arena permits accessing the stub from multiple threads, but does not make state inside the callback thread-safe.
- If a Java callback throws an unhandled exception, **the JVM may terminate abruptly** per the `Linker.upcallStub` contract.
- The callback must catch errors and turn them into return values or statuses understood by the native API, never letting exceptions escape to C.
- Do not close the arena until you are sure the native library no longer retains or invokes the function pointer.

This stub-creation example is **not** a guide to using this comparator directly for every C library; check the actual callback typedef and data alignment/types.

## 16. Native Pointers and Ownership Responsibilities

In a C API, a function may:

1. Receive a pointer and **only read** from it before the call finishes.
2. Retain the pointer for **asynchronous processing after the function returns**.
3. Allocate a memory region and return a pointer to the caller.
4. Require the caller to free the memory using a dedicated release function.
5. Return a pointer to library-owned internal data that **must not be freed by the caller**.

These are **different contracts** and cannot be inferred from the `MemorySegment` type alone.

### 16.1. Ownership Matrix

| C API | Ownership | What the Java Application Must Do |
|---|---|---|
| Function uses buffer only during the call | Caller holds buffer | Arena must remain alive until the downcall returns |
| Function retains pointer for async work | Caller or library per contract | Keep arena alive until native code confirms completion |
| Function returns malloc-allocated pointer | Caller may have to free | Call the exact native free function; do not guess |
| Function returns pointer to internal memory | Library owns it | Do not free; do not use after library destroys/mutates data |
| Function retains callback pointer | Stub created by Java | Keep arena and callback state alive until unregister succeeds |

A classic bug is passing the address of a segment in a confined arena to native code and closing the arena as soon as the Java call returns while native code still holds the pointer. **FFM has no magic to keep a pointer safe if C code retains it.**

### 16.2. Reinterpret Is Not Pointer Validation

A symbol address, pointer from a native function, or callback pointer can be a 0-byte segment. Some APIs allow `reinterpret` or `AddressLayout.withTargetLayout` to enable dereferencing with a declared size.

This is a **restricted operation** because Java cannot verify that the pointer actually points to valid memory of sufficient size. Do not use `reinterpret(Long.MAX_VALUE)` or expand pointers using untrusted metadata to "bypass bounds checks."

Before dereferencing a pointer, you must know:

- Can it be NULL?
- How many bytes long is the region?
- What are the alignment and byte order?
- Who owns the memory and when is it freed?
- Can another thread modify or free it concurrently?

## 17. FFM Compared to JNI and Pure Java Alternatives

`Java Native Interface (JNI)` remains a supported technology; it should not be claimed that JNI has been removed. FFM addresses many common difficulties when writing new bindings, especially for libraries providing a **C ABI**.

| Criterion | FFM API | JNI |
|---|---|---|
| Defining C calls from Java | `Linker` and `FunctionDescriptor` | `native` methods and JNI bridge layer |
| Hand-written C "glue" code | Unnecessary in many cases | Often required |
| Off-heap memory control | `Arena` and `MemorySegment` | Possible via C/JNI code, DirectByteBuffer |
| Complex binary structures | `MemoryLayout` / `VarHandle` | Defined via custom Java/C code |
| Arbitrary Java object access from C | Does not replace all JNI capabilities | JNI is designed specifically for this |
| Pointer/ABI mismatch risk | Still present | Still present |
| Distributing native dependencies | Still required | Still required |
| Native access permission in modern Java | Some operations restricted | Corresponding JNI operations are also subject to native access policy |

If the application only works on `List`, `Map`, `byte[]`, and standard Java I/O, **FFM is unnecessary**. Choose it only when there is a clear requirement for native memory or foreign functions.

If a library has a C++ API with classes, templates, exceptions, and name mangling, `Linker` does not automatically understand the full C++ model. A **C-compatible facade** or specialized binding may still be necessary.

## 18. Suitable Use Cases

### 18.1. Leveraging Proven C Libraries

An organization has a stable C library for specialized math, codecs, or hardware devices. FFM can create downcalls directly instead of writing separate JNI glue layers for every function.

**Conditions:** stable C ABI, standard headers, managed library versions, and clear ownership rules.

### 18.2. Reading Binary Structures or Interfacing with Hardware

For files or buffers containing records with fixed offsets and alignments, `MemoryLayout` and `VarHandle` make code easier to verify than scattering manual offset arithmetic.

**Conditions:** well-specified data format, controlled endianness, padding, record count, and byte range.

### 18.3. Accessing Large Data Files via Memory Mapping

Data-processing applications can map a file region and read records by offset without loading the entire file into a `byte[]`.

**Conditions:** access benefits from mapping, sufficient OS resources, no unsynchronized file modifications, and a clear cleanup policy.

### 18.4. Temporary Buffers for a Native Call

A Java method needs to create a C string or parameter struct, call a native function, read the result, and free immediately.

**Preferred pattern:** `try (Arena arena = Arena.ofConfined())` with the downcall inside the scope. Confirm native code does not retain the pointer after returning.

### 18.5. Callbacks from a Native Library

A C library requires a callback to report events, progress statistics, or serve as a comparator.

**Conditions:** exact callback ABI, sufficient stub lifetime, handling exceptions inside the Java callback, synchronizing state, and unregistering before closing the arena.

## 19. When Not to Rush into Using FFM

- **Ordinary business data**: `record`, collections, arrays, and Java objects are usually simpler and safer.
- **Plain network send/receive**: `HttpClient`, `SocketChannel`, or Netty/suitable frameworks do not necessarily need self-managed off-heap memory.
- **Reading small files**: `Files.readAllBytes` or `InputStream` usually suffices.
- **Isolating untrusted code**: calling a native library in the same JVM can crash the entire process; consider process isolation.
- **No clear C ABI**: guessing descriptors can cause corruption and should not be implemented from function names alone.
- **No measured performance benefit**: FFM and native boundary overhead can make a solution more complex without being faster.
- **Libraries with frequently changing ABIs**: consider binding-generation tools and appropriate verification processes.

Do not use FFM as a shortcut to "bypass" Java safety boundaries. Privileged native operations require security review and library provenance checks before deployment.

## 20. Performance and Operational Costs

FFM can reduce the need for JNI glue code or data conversion overhead in certain paths, but it is **not faster than pure Java code by default**.

Costs to evaluate:

| Cost | Example |
|---|---|
| Native allocation/deallocation | Creating many small arenas or allocating per record |
| Segment checks | Bounds, lifetime, thread-confinement |
| Data conversion | Java String to UTF-8 C string; struct layout; heap → native copy |
| Native boundary | Java ↔ C control-transfer overhead |
| Cache/TLB management | Large random memory accesses |
| File mapping and page faults | Data pages not yet resident in physical memory |
| Synchronization | Shared arena, multiple threads reading/writing one region |
| Library variance | ABI, compiler optimizations, and dependency versions |

### 20.1. Do Not Measure Native Call Cost with a Meaningless Loop

A tiny single-run microbenchmark can be skewed by warm-up, JIT, GC, page faults, CPU scaling, and data volume. If you need to compare FFM against Java, use a dedicated benchmarking tool like **JMH**, with realistic workloads and consumed results to prevent dead-code elimination.

Compare **equivalent tasks**:

- Java arrays against FFM memory segments.
- A Java parser against a native parser including data-transfer costs.
- `FileChannel`/`ByteBuffer` against a mapped `MemorySegment` on the same dataset.
- Operation duration and total memory consumption, not just single-call latency.

### 20.2. Measure Total Process Memory, Not Only -Xmx

`-Xmx` caps the Java heap, **not total JVM RAM**. The process also uses metaspace, thread stacks, code cache, direct/native buffers, and memory allocated via FFM.

When using FFM with large memory volumes, monitor:

- Process resident set size / working set.
- Off-heap allocation and reclamation rates.
- Number of live arenas.
- Virtual memory / address space usage.
- Page faults, I/O, and file-mapping latency.
- Failed or timed-out native callbacks/downcalls.

A program with a small heap can still be terminated by the operating system if off-heap allocations grow too large.

## 21. Resource Cleanup When Native Calls Fail

Using a confined arena is usually safest at the Java lifecycle level:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment buffer = arena.allocate(1024);

    // Call native API with buffer.
    // If Java throws an exception, the arena is still closed.
}
~~~

However, distinguish carefully:

- **Ordinary Java exceptions**: try-with-resources guarantees `Arena.close()` is called on block exit.
- **Native code crashing the JVM**: `finally`/try-with-resources cannot be treated as a recovery mechanism for a crashed process.
- **Native API retaining pointers**: closing the arena while native code still uses the pointer creates risk, even if the Java code looks syntactically valid.
- **Native API requiring a dedicated cleanup function**: closing a Java-allocated arena does not automatically call a C library's free function for memory allocated by the library itself.
- **Upcall stub retained by native code**: do not close the arena before unregistering the callback and ensuring all related native calls have completed.

In production designs, define an explicit **ownership protocol**: who allocates, who frees, valid lifetime, synchronization mechanism, and failure handling.

## 22. Native Errors and errno

Not all C functions report errors via exceptions. A function may:

- Return a sentinel value such as `-1` or `NULL`.
- Write error details into `errno` (in many C/POSIX APIs).
- Write an error code into a pointer parameter.
- Use library-specific internal state.

FFM does not automatically turn C error codes into `IOException` or Java exceptions. Callers must **check each function's documented error-reporting convention**.

For some ABIs, `Linker.Option.captureCallState(...)` allows capturing native call error state, such as `errno`, as supported by the linker. This is an advanced feature: state names and capture rules depend on the ABI/platform.

Do not assume that reading `errno` from a subsequent native call still reflects the original error; many other native operations can overwrite thread error state.

## 23. Supporting Tools and Packaging Native Dependencies

### 23.1. jextract and Binding Generation

For large C libraries, manually writing hundreds of `FunctionDescriptor` and `MemoryLayout` definitions is error-prone. **jextract** is a tool in the OpenJDK ecosystem for generating Java bindings from C headers compatible with FFM.

Keep in mind:

- `jextract` is not a class in `java.lang.foreign`.
- Do not assume every JDK 27 distribution bundles an executable `jextract` binary.
- The binding generator version must be compatible with the target JDK.
- Generated code still requires review, especially regarding ownership, callback lifetimes, ABI, and native library loading.
- Do not use generated libraries/bindings while neglecting untrusted-input risk checks.

### 23.2. Packaging Native Libraries

An application may need to distribute:

~~~text
app/
├── app.jar
└── native/
    ├── linux-x64/
    │   └── libexample.so
    ├── macos-arm64/
    │   └── libexample.dylib
    └── windows-x64/
        └── example.dll
~~~

This structure is illustrative, not a convention automatically enforced by the JDK. The application must select the right library per OS/architecture, verify provenance, and pass the appropriate path to `SymbolLookup.libraryLookup(...)` or use a designed native-loading policy.

Do not automatically download and run arbitrary native libraries based solely on a client-supplied library name. A native library can execute code as soon as it is loaded (for instance via initialization hooks) before the application executes any specific downcall.

### 23.3. Modules and Native Permissions

In a JPMS application:

- The FFM API resides in `java.base`, so `requires java.lang.foreign` is not needed.
- If a module calls **restricted FFM methods**, grant `--enable-native-access=<module-name>`.
- Only modules containing code that actually invokes restricted methods need the permission; do not grant broad permission across the entire module graph by default.
- Verify that the runtime image and native libraries are fully packaged for the target deployment platform.

## 24. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `IndexOutOfBoundsException` on `get/set` | Offset or length exceeds segment | Use `byteSize`, compute offsets safely |
| `IllegalStateException` after close | Using a segment whose scope has ended | Do not let segments escape the arena's lifetime |
| `WrongThreadException` | Accessing a confined segment from another thread | Keep on owner thread or use a synchronized shared arena |
| `IllegalCallerException` on downcall/linker | Restricted native access denied | Grant `--enable-native-access` to the right module |
| Illegal native access warning | Permission not granted while runtime is in warn mode | Configure permissions explicitly; test with deny |
| `NoSuchElementException` on findOrThrow | Library does not export requested symbol | Check library/symbol name and platform |
| `WrongMethodTypeException` from invokeExact | Java carrier does not match method handle | Rely on `FunctionDescriptor` and exact method type |
| `IllegalArgumentException` creating downcall | Unsupported ABI/layout or invalid option | Check C signature, canonical layouts |
| Incorrect integer results | Wrong endianness, alignment, offset, or C type size | Check headers/ABI, inspect byte order |
| JVM crash during native call | Bad pointer, native bug, ABI mismatch, or use-after-free | Inspect native code, ownership, diagnostic tools |
| Native callback crashes process | Java callback threw an exception out of an upcall | Catch all exceptions, return a valid error code |
| Off-heap RAM leak | Failing to close arenas or overusing global arena | Use confined/shared arenas and try-with-resources |
| File mapping reads abnormal data | File concurrently modified/truncated | Define synchronization and mapped region lifecycle |
| `OutOfMemoryError` or process killed | Native memory exceeds budget | Cap allocations, monitor RSS/quotas |
| Library works on one machine but not another | Different OS/CPU/ABI/dependencies | Package proper native builds, verify portability |

### 24.1. Downcall Debugging Path

~~~text
Cannot invoke C function?
       |
       v
Right native library for OS/CPU?
       |
       v
Library loaded successfully?
       |
       v
Symbol exported with exact name?
       |
       v
FunctionDescriptor matches header and ABI?
       |
       v
Native access permission granted to module?
       |
       v
Pointer arguments valid, sized, alive?
       |
       v
Does native API require ownership/cleanup?
       |
       v
Check error return codes and diagnostic logs
~~~

When suspecting memory corruption, run in an isolated test environment and use suitable native analysis tools. **Do not automatically retry a native function that is crashing the JVM within the same process**, as memory may already be corrupted.

## 25. Safe Design: Practical Principles

1. **Prefer pure Java APIs** if they clearly meet the requirements.
2. **Restrict native access** only to modules that require it.
3. **Choose the right arena**: confined for local work, shared when multi-threaded access is genuinely needed.
4. **Close arenas at the right time**, without leaving native pointers in use after closing.
5. **Do not abuse the global arena** for bulk allocations.
6. **Compute sizes in `long` and check for overflow** before allocating.
7. **Cap capacities** derived from inputs, including record counts and structure depth.
8. **Specify byte order and alignment explicitly** when exchanging data with files/devices.
9. **Define C pointer ownership** per API.
10. **Verify ABI signatures**, rather than mechanically mapping C types by name.
11. **Do not let Java exceptions escape an upcall** into native code.
12. **Protect concurrent state** when using shared arenas or multi-threaded callbacks.
13. **Verify native dependencies**, manage versions, and check appropriate checksums/signatures.
14. **Monitor off-heap RSS and quotas**, not just heap usage.
15. **Benchmark with realistic workloads**; do not assume native is always faster.

## 26. Decision Table: Should You Choose the FFM API?

| Question | If the Answer Is… | Approach |
|---|---|---|
| Only processing Java objects/arrays? | Yes | Continue using Java heap and collection APIs |
| Need to call a C library with a stable ABI? | Yes | Consider FFM downcall |
| Need native callbacks? | Yes | Upcall stub with clear lifetime and exception policy |
| Need scope-managed off-heap buffers? | Yes | `Arena` + `MemorySegment` |
| Need to read large binary files by offset? | Yes | Consider memory-mapped segments |
| Need to integrate with NIO using ByteBuffer? | Yes | Look at `MemorySegment.ofBuffer`/`asByteBuffer` |
| Need direct C++ class ABI? | Yes | Consider a C-compatible wrapper/appropriate binding |
| Need to run untrusted native code? | Yes | Isolate in a separate process instead of loading into JVM |
| No team capacity to verify ABI, ownership, and security? | Yes | Prefer pure Java or a vetted binding |
| Performance benefit not yet measured? | Yes | Benchmark before adding complexity |

## 27. Hands-On Exercises

### Exercise 1: Off-Heap Array

Create a confined arena, allocate space for 100 `long` values, and write `i * 3` to the `i`-th element. Compute the sum and verify the result.

**Question:** Why should you use `Math.multiplyExact` or a size-checking mechanism when the element count comes from input?

### Exercise 2: Endianness

Create an 8-byte segment, write `0x01020304` using `JAVA_INT.withOrder(BIG_ENDIAN)`, then read each byte individually and verify the order.

**Question:** Why can using the default `JAVA_INT` produce different byte orders across architectures?

### Exercise 3: Struct and Padding

Describe a C struct containing `char kind` and `int value` on a common ABI where `sizeof(int)=4` and `alignof(int)=4`. Use `MemoryLayout.structLayout`, `paddingLayout`, and `byteOffset`.

**Question:** Why must you not assume this 8-byte layout applies to every compiler/ABI without checking?

### Exercise 4: Native strlen

Run `NativeStrlenDemo` on a 64-bit machine where the `strlen` symbol is exposed by default lookup. Test an ASCII string and a Unicode string, comparing:

- `String.length()`.
- Byte count when UTF-8 encoded.
- Result of the `strlen` downcall.

**Question:** Why can these three quantities differ?

### Exercise 5: Arena Lifetime

Create a segment in a confined arena, access it before close, and try accessing it after close; observe `IllegalStateException`. Next, create a shared arena and try accessing it from another thread.

**Question:** A shared arena allows multi-threading, so why is synchronization still required when multiple threads update the same memory region?

### Exercise 6: Native Access Policy

Compile/run the downcall example and compare:

~~~shell
java --enable-native-access=ALL-UNNAMED NativeStrlenDemo
java --illegal-native-access=deny NativeStrlenDemo
~~~

The second command illustrates missing native access permission when switched to deny mode; exact behavior depends on whether the code has been granted access through another configuration.

**Question:** Does `--enable-preview` replace `--enable-native-access`?

## 28. Pre-Production FFM Checklist

- [ ] Does the problem truly require native memory or native functions?
- [ ] Can existing pure Java APIs / ByteBuffer solve it more simply?
- [ ] Have you tested the FFM API on the exact target JDK?
- [ ] Are you using the stable `java.lang.foreign` package rather than old incubator APIs?
- [ ] Have you determined the exact ABI and signature from the library header?
- [ ] Have you verified sizes, padding, and byte order?
- [ ] Is there a byte limit to prevent unbounded allocations?
- [ ] Are arenas managed via scopes and try-with-resources?
- [ ] Have you verified thread ownership and avoided improperly sharing confined segments?
- [ ] Is synchronization properly implemented for shared segments and callbacks?
- [ ] Does the native library retain any pointers after calls return?
- [ ] Do you know who is responsible for freeing every pointer?
- [ ] Do upcalls catch all exceptions and preserve callback lifetimes?
- [ ] Has native access been granted only to the right modules, without unnecessarily broad permissions?
- [ ] Is there a provenance and versioning policy for native libraries?
- [ ] Have you measured total native RAM/RSS and actual CPU consumption?
- [ ] Have you tested on all supported OS/CPU/JDK combinations?
- [ ] Is there a plan for handling native crashes and protecting business data?
- [ ] Have you tested errors, timeouts, cancellation, and cleanup as needed?
- [ ] Have maintenance and deployment trade-offs been documented?

## 29. Summary

- The **FFM API** is Java's current mechanism for working with memory and functions outside the JVM, stabilized in Java 22 and remaining applicable in Java 27.
- `MemorySegment` models **on-heap or off-heap** memory regions; not every segment is native.
- `Arena` manages native memory by lifetime; confined/shared arenas allow controlled deallocation.
- `MemoryLayout` and `ValueLayout` describe size, offset, alignment, and byte order.
- `Linker`, `SymbolLookup`, and `FunctionDescriptor` create **downcalls** to C functions; `upcallStub` creates callbacks for native code to call Java.
- Verifying **ABI, C types, padding, ownership, and lifetime** is mandatory; FFM does not automatically make native code safe.
- Restricted methods must be granted access with `--enable-native-access`. Missing permission may currently produce a warning, but policy is expected to become stricter in future JDKs.
- FFM is useful when C libraries, binary structures, mapped files, or off-heap buffers are needed—**not as the default choice for all Java data**.
- Always manage lifecycles, cap resources, check errors, assess security, and benchmark before going to production.

## Official References

- [java.lang.foreign — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html)
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html)
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [FunctionDescriptor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/FunctionDescriptor.html)
- [Linker — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html)
- [SymbolLookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SymbolLookup.html)
- [Restricted Methods — Java SE 27](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472)
