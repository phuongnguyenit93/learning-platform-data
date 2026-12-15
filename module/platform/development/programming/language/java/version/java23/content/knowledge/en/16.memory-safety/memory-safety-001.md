# Java 23 Drives Replacing Internal Memory Access with Public APIs

Java 23 marks an important step in phasing out memory access approaches that depend on JVM implementation details. The memory-access methods in **sun.misc.Unsafe** are deprecated for removal under JEP 471. The replacements already have a foundation: VarHandle has been standardized since Java 9, and the Foreign Function & Memory API (FFM) became an official API in Java 22.

This guide uses Java 23 as a historical milestone and references JDK 27 documentation. The examples use the FFM API that has been stable since Java 22 and onward; no preview flag is needed. The goal is to choose the right API for each kind of operation, manage memory lifecycles explicitly, and reduce the risk of invalid memory access.

## Why Does Memory Access Need to Change?

Java manages object lifecycles on the heap through the garbage collector. When a program operates only on ordinary Java objects, developers do not have to calculate physical addresses or call memory-deallocation functions themselves.

Certain high-performance libraries, databases, image processors, storage systems, and C/C++ integration applications still need to work with off-heap memory. Common needs include:

- Allocating native memory regions to exchange data with C libraries.
- Reading and writing structured binary data, such as headers, records, or structures corresponding to a C struct.
- Sharing memory regions between Java and a native process or library.
- Performing atomic operations on fields, array elements, or data shared across multiple threads.

For many years, some libraries used **sun.misc.Unsafe** to perform these operations. That API enabled low-level work such as reading/writing by offset, allocating and freeing native memory, copying memory regions, or performing compare-and-set. However, calling code typically had to take responsibility itself for size, offset, alignment, addresses, and when to free memory.

A wrong offset can read or write outside the intended memory region. Freeing memory too early can cause use-after-free bugs. Holding a pointer after the memory region has been freed can crash the JVM or corrupt data. These operations can also depend on how the JVM lays out objects, which is not a stable API contract for applications.

The problem is not that accessing native memory is always wrong. The problem is that application code needs a standardized interface that explicitly expresses the memory region, data types, access bounds, and resource lifecycle.

## Related Milestones

| Version | Change | Significance in Modern Development |
|---|---|---|
| Java 9 — JEP 193 | Introduced VarHandle | Use a standard API to access fields, array elements, and atomic operations with explicit memory modes |
| Java 22 — JEP 454 | FFM API became a final API | Use MemorySegment, Arena, MemoryLayout, and Linker for off-heap memory and native code interop |
| Java 23 — JEP 471 | Deprecated the memory-access methods in sun.misc.Unsafe for removal | Libraries should migrate to standard APIs before the old methods are removed in a future JDK release |
| Java 24 — JEP 498 | Emit warnings when sun.misc.Unsafe memory-access methods are called | Helps detect libraries or code paths that still depend on these methods |
| Java 24 and later — JEP 472 | Prepare to restrict JNI and FFM access to native code | Applications must explicitly declare modules permitted to perform native access |

JEP 471 targets only the group of memory-access methods in **sun.misc.Unsafe**; it should not be interpreted as meaning the entire Unsafe class was removed in Java 23. According to the JDK 27 migration documentation, this group of methods remains marked deprecated for removal, and calling them in JDK 24 and later emits a runtime warning. Therefore, new code should use standard APIs, and legacy code needs a migration plan.

## Choosing Replacement APIs by Task

There is no single API that replaces every use of Unsafe. Identify where the data resides and what operation needs to be performed.

| Need | API to Consider | Reason |
|---|---|---|
| Read/write a field or array element; compare-and-set; atomic update | VarHandle, or AtomicInteger, AtomicLong, AtomicReference | Data types and access modes are explicitly described; no manual field offset calculation |
| Allocate and access native memory regions | FFM: Arena and MemorySegment | Memory regions have sizes, access bounds, and lifecycles tied to an arena |
| Describe a struct, array, or aligned binary data | FFM: MemoryLayout | Size, offset, alignment, and data structure are described via layouts |
| Call functions in a native library | FFM: SymbolLookup, FunctionDescriptor, Linker | Declare symbols and function signatures to link directly from Java |
| Process data used only within Java | Arrays, collections, ByteBuffer, or appropriate high-level Java APIs | No need to move data to native memory without integration requirements or measured performance proof |

### VarHandle for Fields, Arrays, and Atomic Operations

**VarHandle** is a typed reference to a variable or a family of variables, such as an instance field, a static field, or an array element. The API provides multiple read/write modes, including plain, opaque, acquire/release, and volatile, along with atomic operations such as compare-and-set and get-and-add.

The example below creates a VarHandle for the field **value** and increments the value atomically:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class Counter {
        private int value;
        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup()
                        .findVarHandle(Counter.class, "value", int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int incrementAndGet() {
            return (int) VALUE.getAndAdd(this, 1) + 1;
        }
    }

**getAndAdd** returns the value before incrementing and performs an atomic update. If the need is simply a basic counter, **AtomicInteger** is often easier to read. VarHandle is suitable when you need direct control over fields, arrays, or memory ordering modes.

VarHandle is not a replacement for every native pointer. For off-heap memory, a VarHandle created from an FFM layout can be used, while managing the memory region still belongs to **MemorySegment** and **Arena**.

### FFM for Off-Heap Memory

FFM resides in the **java.lang.foreign** package. Its main components include:

- **MemorySegment:** represents a contiguous memory region. A segment can be backed by a Java array on the heap or off-heap native memory.
- **Arena:** allocates and manages the lifecycle of native segments. When an arena is closed, the segments associated with that arena are no longer accessible and the native memory is freed.
- **MemoryLayout:** describes data types, element sequences, structs, unions, size, and alignment.
- **SymbolLookup**, **FunctionDescriptor**, and **Linker:** look up symbols in native libraries, describe function signatures, and create linkages to call those functions from Java.

Example allocating a native memory region holding 10 integers:

    import java.lang.foreign.Arena;
    import java.lang.foreign.MemorySegment;
    import java.lang.foreign.ValueLayout;

    public class NativeMemoryDemo {
        public static void main(String[] args) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment values =
                        arena.allocate(10L * Integer.BYTES, Integer.BYTES);

                for (long i = 0; i < 10; i++) {
                    values.setAtIndex(ValueLayout.JAVA_INT, i, (int) (i * 10));
                }

                int total = 0;
                for (long i = 0; i < 10; i++) {
                    total += values.getAtIndex(ValueLayout.JAVA_INT, i);
                }

                System.out.println(total); // 450
                // values.getAtIndex(ValueLayout.JAVA_INT, 10);
                // Index 10 is outside the segment so the operation will fail.
            }
        }
    }

In the example:

1. **Arena.ofConfined()** creates an arena that allows only the thread owning the arena to access the segment.
2. **arena.allocate(...)** allocates 40 bytes, 4-byte aligned, to store 10 int values.
3. **ValueLayout.JAVA_INT** declares the data type of each element; **setAtIndex** and **getAtIndex** operate by index.
4. The try-with-resources block automatically closes the arena. After closing, the segment is no longer valid for reading or writing.

When the same segment needs to be accessed from multiple threads, use **Arena.ofShared()** and design an appropriate synchronization mechanism yourself. A shared arena allows multiple threads to access it; it does not automatically make read/write operations atomic.

### Arena Lifecycles

| Arena Type | Access Permissions | Lifecycle | Use Case |
|---|---|---|---|
| Arena.ofConfined() | Only the thread that created the arena | Explicitly closed via close() | Native memory work within a single thread or processing scope |
| Arena.ofShared() | Multiple threads | Explicitly closed via close() | Sharing a segment across threads when synchronization rules are in place |
| Arena.ofAuto() | Multiple threads | Automatically reclaimed after the arena and its segments are no longer reachable | Cases needing runtime-managed lifecycles; exact reclamation timing is non-deterministic |
| Arena.global() | Multiple threads | Cannot be closed; memory is never reclaimed | Data with an application-wide lifecycle intentionally kept until the JVM exits |

For resources that must be freed promptly, prefer an explicitly closeable arena and place it in try-with-resources. Do not pick the global arena merely to avoid writing resource-closing code: memory allocated from this arena is not reclaimed for the entire lifetime of the JVM.

## Safety Guarantees Provided by MemorySegment

FFM makes memory region boundaries part of the API model. When accessing a segment, the JVM checks the following key conditions:

**Spatial safety.** A segment has a defined size. The offset and data size of an operation must lie within that region. Out-of-bounds access fails, typically with **IndexOutOfBoundsException**, instead of silently reading or writing adjacent memory.

**Temporal safety.** A segment can be accessed only while its scope is still alive. After the arena has been closed, read/write operations through the segment fail. This helps prevent use-after-free bugs in operations performed through the segment API.

**Thread checks.** A segment belonging to a confined arena can be accessed only by the thread owning the arena. If accessed from an improper thread, the API detects the violation. A shared arena allows access from multiple threads but does not replace synchronization.

**Type and alignment checks.** ValueLayout describes the data type, size, and alignment requirements. Operations incompatible with the segment's alignment fail. MemoryLayout allows complex structures to be described instead of manually adding scattered offsets.

These guarantees apply to operations performed through the FFM API with valid segments and layouts. They do not prove that a called C/C++ library is safe. Native code can still write to invalid addresses, use expired pointers, or corrupt data inside that library itself.

## Safety Boundaries When Calling Native Code

FFM reduces the need to write intermediate JNI layers in many cases, but calling native code remains a risky operation. Function signatures, calling conventions (ABI), data types, alignment, pointer ownership, and deallocation timing must match the native library.

Some FFM operations are marked restricted, such as operations that link native functions or expand a segment from an unsized pointer address. If misused, they can still crash the JVM or cause memory corruption. In particular, do not arbitrarily use **MemorySegment.reinterpret** to assign a size to a pointer without a clear contract for the size and lifecycle of the memory region the pointer targets.

Starting in JDK 24, applications must enable native access for modules performing restricted operations. For example, an application running on the class path can use:

    java --enable-native-access=ALL-UNNAMED -jar app.jar

For modular applications, specify the module names that need native access instead of enabling it for the entire class path. JDK 24 and later also provide the **--illegal-native-access** option; the **deny** mode helps check unauthorized native operations. JDK 27 documentation notes that **warn** is the current default mode and **deny** will become the default in a future JDK release.

In addition, Java's normal memory model does not automatically apply in full to native memory. When multiple threads read or write the same segment concurrently, the application must clearly define ownership, synchronization, and access ordering.

## Roadmap for Migrating Off Unsafe

Migration can be carried out by group of operations:

1. **Find dependency points.** Scan the source code and bytecode of the application and its dependent libraries. The **jdeps** tool has the **--jdk-internals** option to find references to internal APIs. Also check libraries that indirectly wrap calls to Unsafe.
2. **Classify intent.** Identify whether the operation works with Java fields/arrays, native memory, binary data structures, or native function calls.
3. **Choose the right API.** Use VarHandle or Atomic* classes for variable operations and atomic updates; use FFM for native memory and foreign functions; use standard Java data structures if there is no native access requirement.
4. **Upgrade dependent libraries.** If direct calling code does not use Unsafe but a third-party library still does, look for a version that has migrated to standard APIs. Avoid writing your own replacement accessor class using raw addresses.
5. **Test on a new JDK.** Run the application and critical processing paths with detailed warnings or deny mode for Unsafe memory access. For example, on a JDK supporting these options:

       java --sun-misc-unsafe-memory-access=debug -jar app.jar
       java --sun-misc-unsafe-memory-access=deny -jar app.jar

   The **debug** mode helps locate stack traces of call sites; the **deny** mode causes Unsafe memory-access operations to fail so remaining dependent code paths are exposed. Use this mode only during controlled testing because legacy libraries may throw runtime errors.
6. **Re-measure performance and test lifecycles.** Check edge cases, zero sizes, alignment, arena closing, wrong-thread access, multithreading, and errors when calling native libraries. Benchmark with realistic workloads before concluding whether the new API is faster or slower.

Do not mechanically replace every Unsafe call with FFM. JEP 471 focuses on memory-access methods. Each case should be migrated to an API with matching semantics and scope of responsibility.

## Key Points to Remember When Writing New Code

- Use standard APIs: VarHandle for variable operations and FFM for native memory regions.
- Prefer explicit lifecycle management with Arena and try-with-resources.
- Use MemoryLayout to describe structured data and alignment.
- Keep native calls within a small boundary, and carefully verify function signatures, pointer ownership, and native access permissions.
- Do not treat FFM as a protective layer against bugs inside native libraries; native code still needs to be inspected and tested separately.
- Do not use old FFM preview patterns from JDK 19–21 for modern projects. The examples and API signatures here are based on the API finalized in Java 22, with types such as Arena and MemorySegment.

Java 23 clearly demonstrates the direction of moving away from unsupported memory operations in sun.misc.Unsafe. With modern JDKs, the practical choice is to use VarHandle for typed variable access and atomic semantics, use FFM for native memory and interacting with code outside the JVM, and explicitly control lifecycles and native access permissions.

## References

1. [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle introduced in JDK 9.
2. [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API standardized in JDK 22.
3. [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — key change in Java 23.
4. [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — runtime warning starting in JDK 24.
5. [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — preparing to restrict native access.
6. [Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes and atomic operations.
7. [Java SE 26 — MemorySegment API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemorySegment.html) and [Arena API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Arena.html) — access bounds and segment lifecycle management.
8. [Oracle JDK 27 — Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html) — current guide to using FFM.
9. [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — native access, Unsafe, and inspection tools.