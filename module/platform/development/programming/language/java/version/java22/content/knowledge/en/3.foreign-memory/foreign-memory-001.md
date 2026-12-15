# JEP 454 and the Official Model of the Foreign Function & Memory API in `java.lang.foreign`

The Foreign Function & Memory API (FFM API) enables Java programs to work with memory located off-heap and invoke functions provided by native libraries, such as libraries written in C. This API brings memory management, data structure description, and native function linking into a unified model in Java.

JEP 454 finalized the FFM API and made it an official feature starting in JDK 22. In modern Java, the API continues to be provided in the `java.lang.foreign` package of the `java.base` module; the Java SE 26 documentation continues to record the core types of the API with the `Since: 22` milestone. Therefore, when learning this content, use the current standard API without enabling preview features or adding incubator modules.

## 1. Why Does Java Need the Foreign Function & Memory API?

Java runs in the JVM and manages objects on the heap using a garbage collector. However, many real-world systems need to exchange data with software outside the JVM:

- Calling image processing, audio, data compression, cryptography, or high-performance computing libraries already written in C/C++.
- Integrating with operating system, device, or software libraries that expose a native interface.
- Reading and writing data in off-heap memory or memory-mapped files.
- Exchanging binary structures with specific layouts with a native program.

Before the FFM API, Java commonly used the Java Native Interface (JNI) to call native code. JNI remains part of the Java platform, but that integration approach typically requires declaring native methods, generating headers, writing intermediate C/C++ code, and converting data between Java objects and native data types. Managing pointers and memory lifetimes also demands significant careful boilerplate code.

The FFM API provides a more direct approach for functions that conform to the platform ABI. Java describes a function signature using `FunctionDescriptor`, locates the function address using `SymbolLookup`, and then uses `Linker` to create a `MethodHandle` to invoke the function. Memory is represented by `MemorySegment` and its lifetime is managed through `Arena`.

The FFM API does not make every native operation completely safe. It adds bounds and lifetime checks for Java-managed segments, but the program must still provide the correct function signature, the correct data layout, and adhere to the native library's pointer contract.

## 2. The Two Parts of the FFM Model

The FFM API consists of two parts that work together:

1. **Foreign memory access** models memory regions and how data is read from and written to them.
2. **Foreign function access** models native functions and how to invoke them from Java or allow native code to call back into Java.

```mermaid
flowchart TD
    Java[Java code]
    subgraph Memory[Foreign memory access]
        Arena[Arena manages lifetime]
        Segment[MemorySegment represents memory region]
        Layout[MemoryLayout describes data]
        Arena --> Segment
        Layout --> Segment
    end
    subgraph Function[Foreign function access]
        Lookup[SymbolLookup locates function address]
        Descriptor[FunctionDescriptor describes signature]
        Linker[Linker links function]
        Handle[MethodHandle]
        Native[Function in native library]
        Lookup --> Linker
        Descriptor --> Linker
        Linker --> Handle --> Native
    end
    Java --> Arena
    Java --> Lookup
    Java --> Descriptor
    Segment --> Handle
```

On the memory side, `Arena` determines how long a segment lives and which threads may access it. `MemorySegment` is the object representing a contiguous region of memory. `MemoryLayout` describes how to interpret the bytes within that region.

On the function side, `SymbolLookup` looks up a symbol in a library; `FunctionDescriptor` describes the return type and parameters; `Linker` combines the function address with the descriptor to create a `MethodHandle`. When invoking the handle, Java performs a native call according to the ABI of the current operating system and processor.

## 3. Foreign Memory Access: `MemorySegment` and `Arena`

### 3.1. `MemorySegment` Represents Memory

`MemorySegment` represents a contiguous region of memory with a well-defined size. A segment can represent:

- **Heap segment**: a region of memory inside the heap, typically created from a Java array using `MemorySegment.ofArray(...)`.
- **Native segment**: a region of memory outside the heap, typically allocated through an `Arena`.
- **Mapped segment**: a region of memory mapped from a file, for example through the `FileChannel.map` API that accepts an `Arena`.

All segment types share a common access model. When reading or writing, the program supplies a layout to specify the data type, byte order, and alignment, along with an offset in bytes or corresponding index.

Each segment has two important bounds:

- **Spatial bounds**: an access operation must fall within the byte range of the segment. Out-of-bounds accesses are rejected.
- **Temporal bounds**: a segment can only be accessed while the scope attached to it is still alive. If the `Arena` has been closed, accessing segments allocated from that arena fails.

Because of this, Java operations that read or write through `MemorySegment` undergo bounds and lifetime checks. `asSlice(offset, size)` creates a sub-segment that shares the underlying memory with the original segment but has a narrower access range; this operation does not allocate or copy new memory.

### 3.2. `Arena` Controls Lifetime and Thread Access

`Arena` is where native segments are allocated and where the timing of memory deallocation is managed. The four main arena types have different characteristics:

| Creation method | Lifetime | Explicit closing | Multi-thread access |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Bounded | Yes | No; only the thread that created the arena |
| `Arena.ofShared()` | Bounded | Yes | Yes |
| `Arena.ofAuto()` | Bounded, managed by the garbage collector | No | Yes |
| `Arena.global()` | Unbounded | No | Yes |

For work with a clear scope inside a method or block, `Arena.ofConfined()` is usually the easiest option to control. `try-with-resources` can be used to close the arena at the right time. When a segment needs to be shared across multiple threads, use `Arena.ofShared()` and organize data synchronization yourself. A shared arena only permits access from multiple threads; it does not automatically make read and write operations thread-safe or atomic.

`Arena.ofAuto()` lets the garbage collector decide when to release memory after the arena and its associated segments are no longer reachable. This approach does not guarantee a deterministic deallocation time. `Arena.global()` has an unbounded lifetime, so memory allocated from this arena is never released during the lifetime of the JVM. Choose these two types only when that lifetime matches the application's requirements.

Example allocating an array of five integers off-heap:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryExample {
    public static void main(String[] args) {
        long count = 5;

        try (Arena arena = Arena.ofConfined()) {
            long byteSize = count * ValueLayout.JAVA_INT.byteSize();
            long alignment = ValueLayout.JAVA_INT.byteAlignment();
            MemorySegment numbers = arena.allocate(byteSize, alignment);

            for (long i = 0; i < count; i++) {
                numbers.setAtIndex(ValueLayout.JAVA_INT, i, (int) (i * 10));
            }

            for (long i = 0; i < count; i++) {
                System.out.println(numbers.getAtIndex(ValueLayout.JAVA_INT, i));
            }
        } // The arena closes and the native memory is released here.
    }
}
```

`ValueLayout.JAVA_INT` describes an `int` value with its corresponding size and alignment. `setAtIndex` and `getAtIndex` compute the offset from the index based on the layout's size. After the `try` block finishes, the arena closes; the `numbers` segment is no longer valid to access.

### 3.3. Heap Segments and Native Segments Can Share the Same API

If data still resides in a Java array, you can create a heap segment without copying:

```java
int[] values = {10, 20, 30};
MemorySegment segment = MemorySegment.ofArray(values);

int second = segment.getAtIndex(ValueLayout.JAVA_INT, 1);
System.out.println(second); // 20
```

Heap segments allow sharing FFM operations and layouts with existing Java data. However, a heap segment is not a native pointer to pass directly to a C function. When a native function requires a memory address, allocate an appropriate native segment or use a data exchange mechanism supported by the library.

## 4. `MemoryLayout`: Describing Data Structures in Memory

A region of memory is just a sequence of bytes. To interpret that sequence of bytes correctly, the program needs to know the data type, size, alignment, byte order, and field positions. `MemoryLayout` provides a declarative model for this information.

Commonly used layouts include:

| Layout | Meaning |
| --- | --- |
| `ValueLayout` | Basic values such as `int`, `long`, `float`, `double`, or addresses (`ADDRESS`). |
| `SequenceLayout` | A sequence of elements with the same layout, typically used to describe arrays. |
| `StructLayout` | Fields placed sequentially in a structure. |
| `UnionLayout` | Multiple fields sharing the same starting memory address. |
| `PaddingLayout` | Padding added explicitly to describe gaps within a structure. |

Example describing a C structure with an `int` field `id` and a `double` field `score` on a 64-bit ABI that typically aligns `double` to 8 bytes:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

final class RecordLayoutExample {
    static final MemoryLayout RECORD = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("id"),
        MemoryLayout.paddingLayout(4),
        ValueLayout.JAVA_DOUBLE.withName("score")
    );

    static final VarHandle RECORD_ID = RECORD.varHandle(
        MemoryLayout.PathElement.groupElement("id")
    );
}
```

In this example, four bytes of padding describe the gap between the two fields. `structLayout` places components in declaration order; it does not automatically infer all padding rules of every C compiler. The actual layout of a `struct` depends on the ABI, compiler, and native declaration. Always check the library's headers and documentation, or use an appropriate binding generator tool, before accessing production data.

Once you have a layout, the program can allocate the exact size with `arena.allocate(RECORD)` and use a `VarHandle` or layout path to access named fields. Layouts can also describe nested arrays, unions, pointers with target layouts, and fields with byte orders different from the native order.

## 5. Foreign Function Access: Calling Native Functions

### 5.1. Core Components

- `Linker.nativeLinker()` obtains the linker for the ABI of the operating system and processor running the JVM.
- `SymbolLookup` finds the address of a symbol, typically the address of a function in a native library. `defaultLookup()` searches in a set of common libraries provided by the linker; the exact set of symbols may vary by platform.
- `FunctionDescriptor` describes the layouts of the return value and each parameter according to the native ABI.
- `MethodHandle` is a callable Java object. `Linker.downcallHandle(...)` creates a handle to call from Java to native code; `Linker.upcallStub(...)` creates a function pointer so native code can call back into Java.

The typical sequence for a downcall is:

1. Obtain the `Linker` for the current platform.
2. Locate the function address using `SymbolLookup`.
3. Declare a `FunctionDescriptor` that matches the native signature exactly.
4. Create a `MethodHandle` using `downcallHandle`.
5. Prepare arguments and memory with a sufficiently long lifetime, then invoke the handle.

### 5.2. Example: Calling the C Library Function `strlen`

In C, `strlen` accepts a C string terminated by a `\0` byte and returns its length in bytes with type `size_t`. The size and corresponding Java type of `size_t` depend on the ABI. You can obtain the canonical layout of this type from `Linker.canonicalLayouts()` instead of assuming `size_t` is always `long`.

The following example uses `strlen` from the standard C library, following the lookup approach illustrated in the Java documentation:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class StrlenExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        MemoryLayout sizeT = linker.canonicalLayouts().get("size_t");

        MethodHandle strlen = linker.downcallHandle(
            linker.defaultLookup().findOrThrow("strlen"),
            FunctionDescriptor.of(sizeT, ValueLayout.ADDRESS)
        );

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment cString = arena.allocateFrom("Xin chào Java");
            long byteLength = (long) strlen.invoke(cString);
            System.out.println(byteLength);
        }
    }
}
```

`allocateFrom(String)` encodes the string in UTF-8 and appends the C `\0` terminator byte. Therefore, `strlen` returns the number of UTF-8 bytes before the terminating byte, which does not necessarily equal Java's `String.length()`. `ValueLayout.ADDRESS` describes the pointer parameter; the return layout is obtained from the `size_t` type name provided by the linker. `invoke` allows converting to an appropriate primitive return type when the `size_t` layout of the current ABI has different carriers.

This example relies on `defaultLookup()` finding the `strlen` symbol in the platform's standard C library. Available libraries and symbols can differ across operating systems or processors. When calling a custom library, use `SymbolLookup.libraryLookup(Path, arena)` or the overload taking a library name to load the right library, then find the symbol in that lookup. The lifetime of the lookup is tied to the passed-in arena; closing the arena can end the lifetime of the library loaded via that lookup.

### 5.3. Downcalls and Upcalls

A **downcall** is a call from Java to a native function. `downcallHandle` returns a `MethodHandle`, so the handle can be stored and reused instead of recreated on every call. The handle's signature is determined by the `FunctionDescriptor` and ABI rules.

An **upcall** is the reverse direction: Java provides a method handle, and `upcallStub` creates a function pointer that native code can call. This is how Java callbacks are passed to native libraries, for example when a library requires a comparator function or an event handler. The arena passed to `upcallStub` determines the lifetime of the function pointer; native code must not continue calling the pointer after the arena has been closed.

## 6. Native Access and Safety Boundaries

Certain FFM operations are marked as **restricted** because the JVM cannot verify on its own whether they are safe. Important examples include creating a downcall handle, creating an upcall stub, loading a library via `SymbolLookup.libraryLookup`, changing segment bounds via `MemorySegment.reinterpret`, and attaching a target layout to an address via `AddressLayout.withTargetLayout`.

Applications using restricted operations must be granted native access. For applications running on the classpath, you can launch as follows:

```bash
java --enable-native-access=ALL-UNNAMED StrlenExample
```

For modular applications, you should enable native access only for the modules that genuinely require this permission:

```bash
java --enable-native-access=com.example.nativebridge -m com.example.nativebridge/com.example.Main
```

JDK 24 and later emit warnings when native access is not explicitly enabled under current defaults; the platform's direction is to tighten this access control in future releases. Therefore, applications should explicitly declare which modules need native access rather than relying on default behavior.

`MemorySegment` checks cannot completely protect the native code side. For example, Java can verify that a passed-in segment is alive and that Java accesses stay within segment bounds, but it cannot prevent a C function from writing past the memory region if the C function itself mishandles the pointer. Likewise, the linker cannot infer the true signature of a symbol from the library; an incorrect `FunctionDescriptor` can lead to undefined behavior, memory corruption, or an abnormal JVM termination.

Be especially careful with pointers returned from native code. An address does not inherently indicate the size of the memory region or when the memory is freed. A segment representing such a pointer usually has a size of 0. Only expand its bounds using restricted APIs such as `reinterpret` when the library's contract provides a reliable size and lifetime; do not guess the size or use an arbitrarily large bound to read data.

Native memory also lies outside the normal guarantees of the Java Memory Model. If multiple threads read or write the same native segment concurrently, the application must design an appropriate synchronization mechanism itself. Using `Arena.ofShared()` only solves multi-thread access permission; it does not resolve data races on its own.

## 7. When Should You Use the FFM API?

The FFM API is well suited when an application needs to call functions following a native ABI, share data with a C library, access binary structures with a known layout, or manage off-heap memory with an explicit deallocation point. For C++ libraries with complex interfaces, a wrapper layer exporting functions under a C ABI generally keeps the integration boundary more stable.

You do not need to introduce FFM into every Java application. If standard Java APIs already satisfy your requirements, continue using them. If JNI is needed because an existing library or system depends on JNI, JNI remains supported by the platform; JEP 454 does not remove JNI. FFM is the standard, more direct, and easier-to-manage option for many memory access and native invocation scenarios.

Before deploying an FFM integration to production, confirm the following points:

- The native library exists in the exact required version and for the target OS/processor architecture.
- The `FunctionDescriptor` matches the actual C signature, including return type, parameters, pointers, variadic types, and ABI rules.
- Layouts for `struct`, `union`, arrays, and padding match the native header.
- The arena stays alive long enough for the entire duration native code uses the segment or callback; the arena is closed at the proper time.
- Native access is enabled for the exact modules that require it.
- Tests cover data boundaries, native errors, concurrency, and all supported platforms.

## 8. Key Takeaways

JEP 454 made the FFM API a standard API starting in Java 22. The official model clearly separates two responsibilities: `MemorySegment` together with `Arena` manage and bound memory regions; `SymbolLookup`, `FunctionDescriptor`, and `Linker` describe, locate, and invoke native functions via `MethodHandle`. `MemoryLayout` bridges the two parts by accurately describing data structures passed across the Java/native boundary.

The key point to remember when using it is that FFM provides useful checks on the Java side, but it does not replace understanding the ABI, function signatures, struct layouts, native access permissions, and library lifetime contracts. These are the prerequisites for native integrations to work correctly and reliably on modern Java.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [Package `java.lang.foreign` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/package-summary.html)
- [MemorySegment — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Arena — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Arena.html)
- [Linker — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Linker.html)
- [MemoryLayout — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [Restricted methods — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/doc-files/RestrictedMethods.html)
- [Oracle Java Core Libraries Developer's Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/core/java-core-libraries-developer-guide.pdf)
