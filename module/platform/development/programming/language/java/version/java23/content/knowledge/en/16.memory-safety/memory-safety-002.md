# Distinguishing Field, Array, and Off-Heap Memory Access

Java provides multiple ways to access data depending on whether the data resides in an object, in an array, or in off-heap memory. For ordinary fields and arrays, Java manages memory on the heap and enforces type, index, and object lifecycle checks. When low-level operations or native data access are needed, VarHandle and the Foreign Function & Memory API (FFM) can be used to describe location, data types, access ordering, and memory lifecycle.

On JDK 27, **VarHandle** has been a stable API since Java 9; the **Foreign Function & Memory API** has been stable since JDK 22 under JEP 454. This article uses Java SE 27 APIs. The examples do not require enabling preview or incubator features. The memory-access methods of `sun.misc.Unsafe` were deprecated for removal in JDK 23 and emit warnings when called in JDK 24 and later; they should not be used in new code.

## 1. Three Storage Locations and How Java Accesses Them

Three main categories can be distinguished:

| Storage Location | Examples | Common Access Approach | Lifecycle Management |
|---|---|---|---|
| Object/class field | `account.balance`, `Config.TIMEOUT` | Direct field access; VarHandle when special access modes are needed | Object/class is managed by the JVM and GC |
| Array element | `values[i]`, `names[i]` | Array syntax; VarHandle when atomic or memory ordering is needed | Arrays are objects on the Java heap, managed by GC |
| Off-heap memory | Native buffers, C memory, mapped files | MemorySegment, Arena, MemoryLayout, ValueLayout; direct ByteBuffer in some I/O scenarios | Arena or an explicit memory-ownership mechanism |

The differences are not limited to physical location. They also involve **access coordinates**, **bounds checking**, **alignment**, **memory ordering**, and **who is responsible for freeing the memory**.

~~~mermaid
flowchart TD
    A["Java code"] --> B["Field"]
    A --> C["Array element"]
    A --> D["Off-heap region"]
    B --> E["Object / Class + VarHandle"]
    C --> F["Array + index + VarHandle"]
    D --> G["MemorySegment + MemoryLayout"]
    G --> H["Arena manages lifecycle"]
~~~

## 2. Field Access: Object Fields and Static Fields

### Direct Access

The usual approach is to use Java syntax:

~~~java
final class Account {
    private int balance;
    private static int accountCount;

    void deposit(int amount) {
        balance += amount;
    }

    int balance() {
        return balance;
    }

    static int accountCount() {
        return accountCount;
    }
}
~~~

The compiler and JVM handle field access according to the declared type, access permissions, and object state. For an instance field, a receiver object is required; for a static field, the field belongs to the class and no receiver object is needed.

A field can hold a primitive or a reference. If a field holds a reference, GC tracks that reference to determine which objects remain reachable. Java does not require developers to compute the physical address of a field; its actual location can change when GC moves objects.

### Using VarHandle When Access Control Is Needed

VarHandle is a strongly typed reference to a variable. It can point to an instance field, a static field, an array element, or a component of an off-heap memory structure. A VarHandle specifies:

- **Variable type:** the data type of the value being read or written.
- **Coordinate types:** the values used to identify the specific variable, such as a receiver object or an array and index.
- **Access mode:** how to read, write, or update, such as plain, volatile, acquire/release, or compare-and-set.

Example obtaining a VarHandle for an instance field:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Account {
    private int balance;

    private static final VarHandle BALANCE;

    static {
        try {
            BALANCE = MethodHandles.lookup()
                    .findVarHandle(Account.class, "balance", int.class);
        } catch (NoSuchFieldException | IllegalAccessException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int balance() {
        return (int) BALANCE.get(this);
    }

    boolean updateBalance(int expected, int next) {
        return BALANCE.compareAndSet(this, expected, next);
    }
}
~~~

`findVarHandle` takes the class declaring the field, the field name, and the field type. The returned VarHandle has a coordinate type of `Account` because a receiver object is needed to identify the instance field. Therefore:

- `BALANCE.get(account)` reads the field on the passed object.
- `BALANCE.set(account, value)` writes the field if that access mode is supported.
- `BALANCE.compareAndSet(account, expected, next)` updates atomically if the current value matches the expected value.

For static fields, use `findStaticVarHandle`. A static field needs no receiver, so the corresponding VarHandle has no coordinate types:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Metrics {
    private static int requestCount;
    private static final VarHandle REQUEST_COUNT;

    static {
        try {
            REQUEST_COUNT = MethodHandles.lookup()
                    .findStaticVarHandle(
                            Metrics.class, "requestCount", int.class);
        } catch (NoSuchFieldException | IllegalAccessException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    static int nextRequestNumber() {
        return (int) REQUEST_COUNT.getAndAdd(1);
    }
}
~~~

`getAndAdd(1)` is an atomic read-modify-write operation. Writing `requestCount++` or using `get` followed by `set` separately allows multiple threads to overwrite each other's updates.

### Access Permissions and Final Fields

`MethodHandles.lookup()` creates a Lookup carrying the access privileges of the calling class. Access checking is performed when the VarHandle is created. If a VarHandle points to a private field, keep the handle within a trusted scope; do not pass it to untrusted code if you do not want that code to be able to access the field.

VarHandle can read `final` fields, but write and atomic update access modes are not supported for final fields. Calling an unsupported access mode throws `UnsupportedOperationException`.

### Choosing Memory Ordering for Fields

VarHandle provides the following groups of access modes:

| Group | Read | Write | Meaning |
|---|---|---|---|
| Plain | `get` | `set` | Creates no inter-thread ordering |
| Opaque | `getOpaque` | `setOpaque` | Coherent for the same variable; does not publish other data |
| Acquire / Release | `getAcquire` | `setRelease` | Creates one-way ordering when paired properly |
| Volatile | `getVolatile` | `setVolatile` | Has volatile semantics and a total order among volatile actions |
| Atomic update | `compareAndSet`, `getAndAdd`... | — | Atomic updates according to the corresponding access mode |

If a field is declared `volatile` but a VarHandle accesses it using `get`, that read still uses plain semantics. The VarHandle access mode determines the memory semantics for that access and overrides ordering effects from the field declaration. Avoid mixing multiple access modes on the same variable unless the protocol has been proven under the Java Memory Model.

## 3. Array Element Access

### Direct Access by Index

Arrays are objects on the heap. Java provides direct syntax:

~~~java
int[] scores = {72, 85, 91};
int first = scores[0];
scores[1] = 88;
~~~

When accessing an array, the JVM checks that the array reference is non-null and the index is within valid bounds. A negative index or one greater than or equal to the array length throws `ArrayIndexOutOfBoundsException`. For reference arrays, write operations also perform a runtime element type check to ensure an object of the wrong component type is not stored.

Primitive arrays store primitive values; reference arrays store references to objects. Multidimensional arrays in Java are actually arrays containing other arrays, so each level has its own bounds and lifecycle.

### Using VarHandle for Array Elements

A VarHandle for array elements can be created with `MethodHandles.arrayElementVarHandle`:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

int[] values = new int[4];
VarHandle element = MethodHandles.arrayElementVarHandle(int[].class);

element.set(values, 2, 17);

int current = (int) element.get(values, 2);
boolean updated = element.compareAndSet(values, 2, 17, 18);
~~~

The coordinate types of this VarHandle are `(int[], int)`: the first argument is the array, and the second argument is the index. The variable type is `int`.

An array element VarHandle is useful when you need:

- Atomic updates on an element, such as `compareAndSet` or `getAndAdd`.
- Volatile/acquire/release access modes on an element.
- A general abstraction to operate on multiple kinds of fields and arrays using the same VarHandle mechanism.

For ordinary reads and writes, `array[index]` syntax is usually easier to understand. There is no need to create a VarHandle if you are not using special access modes or abstractions.

### Arrays and VarHandles Share the Same Safety Bounds

VarHandle does not turn an array into raw memory. The array reference and index are still checked. If the array is null, the operation throws `NullPointerException`; if the index is out of range, it throws `ArrayIndexOutOfBoundsException`. The value type must also be compatible with the VarHandle's variable type.

For reference arrays, VarHandle can support atomic updates on individual elements. However, atomically updating a single element does not automatically protect invariants spanning multiple elements or multiple arrays. When a group of values must be updated consistently, use a lock or design an appropriate synchronization protocol.

## 4. Off-Heap Memory and the Foreign Function & Memory API

### On-Heap and Off-Heap

**On-heap memory** is memory belonging to the Java heap and managed by the garbage collector. Objects, arrays, and ordinary instances live on the heap. When an object is no longer reachable, GC can reclaim the memory.

**Off-heap memory** is memory located outside the Java heap. It is commonly used when exchanging data with native libraries, processing large buffers, mapping files, or controlling memory lifecycles outside GC. GC does not automatically reclaim a native region just because a Java variable no longer holds a reference to it; the program must use an appropriate lifecycle management mechanism.

The FFM API in the `java.lang.foreign` package provides standard abstractions:

| Component | Role |
|---|---|
| `MemorySegment` | Represents a contiguous memory region, either on-heap or off-heap |
| `Arena` | Allocates and controls the lifecycle of native memory segments |
| `MemoryLayout` | Describes data structure, size, offset, and alignment |
| `ValueLayout` | Describes a single value such as int, long, float, address, and byte order |
| `SegmentAllocator` | Allocates segments by size or layout |
| `VarHandle` | Accesses values in a segment by layout and coordinates |

A point to remember: using `MemorySegment` does not mean the data is always off-heap. The API can also create heap segments backed by primitive arrays. Where the memory lives depends on how the segment is created.

### MemorySegment for Primitive Arrays on the Heap

For example, creating a segment backed by an `int[]`:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

int[] numbers = {10, 20, 30, 40};
MemorySegment heapSegment = MemorySegment.ofArray(numbers);

heapSegment.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

System.out.println(numbers[1]); // 99
~~~

The segment and the array access the same memory region; writing through the segment modifies the original array rather than creating a copy. A heap segment keeps the array reachable, can be accessed from any thread, and continues to be managed by GC as heap data.

Heap segments are useful when you want a unified access model with off-heap segments or need to use MemoryLayout/VarHandle for structured data. If you are only manipulating ordinary Java arrays, array syntax is usually simpler.

## 5. Arena Manages Off-Heap Memory Lifecycles

A native segment is allocated through an Arena. The Arena controls when the memory region remains valid and which threads are permitted to access it.

Four main Arena types:

| Arena | Lifecycle | Access Permissions | Explicitly Closeable? |
|---|---|---|---|
| `Arena.ofConfined()` | From creation until close | Only owner thread | Yes |
| `Arena.ofShared()` | From creation until close | Multiple threads | Yes |
| `Arena.ofAuto()` | GC-managed, non-deterministic deallocation timing | Multiple threads | No |
| `Arena.global()` | Unbounded | Multiple threads | No |

For data processing within a method scope, `Arena.ofConfined()` is usually the right choice because its lifecycle is clear and no multithreaded access synchronization is needed:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

static int sumNativeValues() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment data = arena.allocate(
                4L * Integer.BYTES, ValueLayout.JAVA_INT.byteAlignment());

        data.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
        data.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
        data.setAtIndex(ValueLayout.JAVA_INT, 2, 30);
        data.setAtIndex(ValueLayout.JAVA_INT, 3, 40);

        int sum = 0;
        for (long i = 0; i < 4; i++) {
            sum += data.getAtIndex(ValueLayout.JAVA_INT, i);
        }
        return sum;
    } // Arena closes and native memory is freed here
}
~~~

After the arena closes successfully, every segment belonging to that arena is invalidated. Accessing a segment after this point throws `IllegalStateException`. With a confined arena, accessing from another thread or closing from a non-owner thread throws `WrongThreadException`.

`Arena.ofShared()` allows multiple threads to access a segment. However, a shared arena controls only lifetime and thread accessibility; it does not automatically synchronize content reads and writes. If multiple threads modify data concurrently, you must still use locks, VarHandle atomic access, or an appropriate synchronization protocol.

`Arena.ofAuto()` and `Arena.global()` can be used when a different lifetime is needed, but they are not suitable replacements for a deterministic native memory lifecycle: a global arena does not free memory; an auto arena lets GC decide when to free it. For large native allocations or memory that must be reclaimed immediately after a task, prefer an explicitly closeable arena.

## 6. MemoryLayout and ValueLayout Describe Data Structures

Off-heap memory is just a sequence of bytes. The JVM does not inherently know whether those bytes represent an int, float, pointer, or C struct. MemoryLayout describes how to interpret the byte region:

- `ValueLayout` describes a single value and its carrier type.
- `SequenceLayout` describes a sequence of elements with the same layout.
- `StructLayout` describes components of different types placed sequentially.
- `UnionLayout` describes components all starting at the same offset.
- `PaddingLayout` describes padding regions for alignment.

For example, a native struct with a one-byte kind and an int value can be described as:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

MemoryLayout taggedValue = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("value")
);
~~~

Three padding bytes are added so that the int component starts at an offset satisfying 4-byte alignment. When exchanging data with a native library, the layout must match the native side's ABI and struct declaration exactly, including padding, alignment, byte order, and address size.

### Byte Offset and Element Index

MemorySegment access methods use two ways to specify position:

- `segment.get(ValueLayout.JAVA_INT, byteOffset)`: offset in bytes.
- `segment.getAtIndex(ValueLayout.JAVA_INT, index)`: logical index; the byte offset is calculated as `index * layout.byteSize()`.

Example:

~~~java
int atByteOffset = segment.get(ValueLayout.JAVA_INT, 8);
int atElementIndex = segment.getAtIndex(ValueLayout.JAVA_INT, 2);
~~~

With `JAVA_INT` having a size of 4 bytes, both examples access the same offset 8 if the segment starts at the same address. Do not confuse an element index with a byte offset, especially when reading structures with mixed data types.

### Byte Order and Alignment

`ValueLayout.JAVA_INT` uses native byte order and 4-byte alignment. If file or network data is stored in big-endian, specify it explicitly:

~~~java
import java.nio.ByteOrder;
import java.lang.foreign.ValueLayout;

ValueLayout bigEndianInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
int value = segment.get(bigEndianInt, 0);
~~~

An access operation must satisfy the layout's alignment. If data is packed at an unaligned offset, an unaligned layout such as `ValueLayout.JAVA_INT_UNALIGNED` can be used when appropriate. Atomic VarHandle operations are supported only at aligned addresses; do not use unaligned layouts while assuming atomic updates.

## 7. VarHandle Off-Heap Access via Layouts

MemoryLayout and ValueLayout can create VarHandles to access a value in a MemorySegment. Assume `segment` has been allocated and is still within a valid scope:

~~~java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

VarHandle intAtOffset = ValueLayout.JAVA_INT.varHandle();

// Coordinate types: (MemorySegment, long byteOffset)
int value = (int) intAtOffset.get(segment, 8L);
intAtOffset.set(segment, 8L, 123);
~~~

To access elements by index, use `arrayElementVarHandle`:

~~~java
VarHandle intAtIndex = ValueLayout.JAVA_INT.arrayElementVarHandle();

// Coordinate types: (MemorySegment, long baseOffset, long index)
intAtIndex.set(segment, 0L, 2L, 123);
int value = (int) intAtIndex.get(segment, 0L, 2L);
~~~

A VarHandle created from a layout provides access modes like a regular VarHandle, but which modes are supported also depends on the carrier type, alignment, and layout properties. The MemorySegment API checks bounds, scope, thread accessibility, and alignment on access. Do not assume every VarHandle mode is available for every layout or address.

## 8. Direct ByteBuffer Still Has Its Own Role

`ByteBuffer.allocateDirect(capacity)` creates a direct buffer. The contents of a direct buffer can reside off-heap; the JVM attempts to use direct buffers directly for native I/O to reduce copying through intermediate buffers.

Direct ByteBuffer remains a current API in NIO and is useful when working with channels or libraries that accept `ByteBuffer`. However, allocating and freeing direct buffers is often more expensive than heap buffers; its impact on memory footprint is also less obvious. Use it for large, long-lived buffers involved in native I/O, and only when the benefit has been measured.

| Criterion | Direct ByteBuffer | MemorySegment / Arena |
|---|---|---|
| Focus | Byte-oriented I/O and buffer operations | Accessing memory regions with layouts, heap or native |
| Lifecycle | Buffer object managed by Java; native region is not freed immediately upon block scope exit | Arena can free memory explicitly and invalidate segments |
| Data access | get/put by byte or primitive, view buffers | ValueLayout, MemoryLayout, byte offset, element index, VarHandle |
| Bounds checking | Buffer checks position/limit/capacity per API | Segment checks spatial bounds, temporal bounds, alignment, and thread access |
| Suitable cases | NIO channels, native I/O | Native data structures, FFM, file mapping, regions needing deterministic lifetime |

A MemorySegment backed by a ByteBuffer can be created with `MemorySegment.ofBuffer(buffer)`. When doing so, the segment shares the memory region backing the buffer; it is not a copy. You must respect the lifecycle of both the buffer and the segment, and not access the data region after the backing resource becomes invalid.

## 9. Avoiding sun.misc.Unsafe Memory-Access Methods

The memory-access methods of `sun.misc.Unsafe` were once used by many libraries to read/write field offsets, perform CAS operations, or allocate native memory. This is an internal API, not a standard choice for new code.

Current milestones:

- JDK 23: `sun.misc.Unsafe` memory-access methods deprecated for removal under JEP 471.
- JDK 24 and later: first call to these methods emits a runtime warning under JEP 498.
- JDK 27: Oracle recommends migrating to VarHandle and the Foreign Function & Memory API.

Replacement options by need:

| Legacy Usage | Standard API to Use |
|---|---|
| Read/write field by offset | VarHandle from `MethodHandles.Lookup` |
| CAS on a field | VarHandle `compareAndSet` or corresponding atomic update |
| Array element access | Array syntax or `MethodHandles.arrayElementVarHandle` |
| Allocate and access native memory | `Arena`, `MemorySegment`, `MemoryLayout` |
| Call native functions and exchange data | FFM Linker, FunctionDescriptor, and MemorySegment |

Do not simply replace each Unsafe call one-for-one with a VarHandle call without reviewing lifetime, bounds, and access semantics. The FFM API provides spatial/temporal bounds checks; a raw native address or a pointer received from an external library still needs proper size, alignment, and lifetime attached.

## 10. Native Access and Restricted Methods

Not every operation with MemorySegment is restricted. Allocating segments with an Arena and accessing segments within bounds are ordinary FFM operations. Some operations that cross the native boundary carry higher risk and are marked restricted, for example:

- `Linker.downcallHandle(...)` and `Linker.upcallStub(...)`.
- `SymbolLookup.libraryLookup(...)`.
- `MemorySegment.reinterpret(...)`.
- `AddressLayout.withTargetLayout(...)`.

Restricted methods can crash the JVM or cause memory corruption if misused. Applications calling these methods must enable native access for the appropriate module, for example:

~~~shell
java --enable-native-access=ALL-UNNAMED -cp app.jar app.Main
~~~

In modular applications, enable native access selectively for the modules that require FFM native interop rather than opening it for the entire class path. Do not use `reinterpret` to guess the size of a pointer region. If the size or lifetime of a native address is not accurately known, reads and writes can go beyond the actual memory region.

## 11. Choosing an Access Approach by Problem

| Problem | Option to Consider | Reason |
|---|---|---|
| Read/write a field in an object | Direct field syntax | Simple, type-safe, and GC-managed |
| Field shared across threads, needing CAS or ordering | VarHandle | Explicit selection of access modes |
| Read/write array by index | Array syntax | Includes bounds and type checks |
| Atomically update an array element | Array element VarHandle | Coordinates consist of array and index |
| Need to describe a primitive array as a contiguous data region | `MemorySegment.ofArray` | Shares layout and segment APIs without copying |
| Working with C structs or native libraries | FFM MemorySegment, MemoryLayout, Arena | Describes layout, alignment, lifetime, and native interop |
| I/O via NIO channels needing direct buffers | Direct ByteBuffer | Buffer API remains well suited for channels |
| Need native memory allocation with deterministic reclamation | Confined/shared Arena | Can be closed and freed within an explicit scope |
| Currently using Unsafe memory access | VarHandle or FFM | Standard APIs replacing methods deprecated for removal |

## 12. Common Mistakes When Accessing Memory

- **Assuming MemorySegment is always off-heap:** a segment can be backed by an array on the heap; check how the segment is created before concluding.
- **Treating VarHandle as a raw pointer:** VarHandle has a variable type and coordinate types; fields, arrays, and segments have different coordinates.
- **Confusing byte offset with element index:** `get` uses byte offsets, whereas `getAtIndex` multiplies the index by the layout size.
- **Ignoring alignment:** an access operation can fail if the address does not satisfy the layout's alignment.
- **Using a segment after the Arena is closed:** the scope is invalidated; access throws IllegalStateException.
- **Accessing a confined segment from another thread:** throws WrongThreadException; use a shared arena if multithreaded access is required.
- **Assuming a shared arena automatically makes data thread-safe:** an arena manages lifetime and access rights, not locks or atomic access.
- **Using Arena.global() for temporary data:** memory is never freed; use an arena with a bounded lifetime when appropriate.
- **Assuming every VarHandle mode is supported off-heap:** alignment and layout determine available access modes.
- **Treating direct ByteBuffer as heap memory:** direct buffers can use native regions and affect off-heap footprint.
- **Continuing to use Unsafe memory-access methods:** these methods are deprecated for removal and emit warnings on current JDKs.
- **Extending pointers with reinterpret without valid bounds:** can read/write past native regions and corrupt the process.

## 13. Checklist When Designing Memory Access

- [ ] Determine whether the data resides in a field, array, heap segment, or native segment.
- [ ] Use field/array syntax for ordinary operations; use VarHandle only when special access modes or abstractions are needed.
- [ ] Verify the coordinate types and variable type of each VarHandle.
- [ ] Choose appropriate memory ordering; use CAS for read-modify-write operations requiring atomicity.
- [ ] With FFM, describe data using ValueLayout/MemoryLayout with correct size, byte order, and alignment.
- [ ] Distinguish byte offsets from logical element indices.
- [ ] Choose an Arena based on lifetime and thread-access requirements.
- [ ] Close confined/shared arenas within the right scope and do not let segments escape their lifetime.
- [ ] Synchronize separately when multiple threads concurrently update data in a shared segment.
- [ ] Use direct ByteBuffer when NIO workloads truly benefit and it has been measured.
- [ ] Avoid Unsafe memory-access methods and restricted FFM methods when there is no clear native interop need.
- [ ] Enable native access only for modules that genuinely need to call restricted methods.

## References

- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html)
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [ByteBuffer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html)
- [Foreign Function and Memory API — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html)
- [Restricted Methods — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html)
- [JEP 193 — Variable Handles](https://openjdk.org/jeps/193)
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471)
- [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498)
- [JDK 27 Migration Guide — Plan for Removal of sun.misc.Unsafe](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html)
