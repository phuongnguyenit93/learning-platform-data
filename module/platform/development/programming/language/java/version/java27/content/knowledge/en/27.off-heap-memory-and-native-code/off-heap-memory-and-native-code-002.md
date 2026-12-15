# Arena, MemorySegment, and Memory Lifecycle

In Java 27, applications can operate on memory **outside the Java heap** (*off-heap/native memory*) through the **Foreign Function & Memory API (FFM API)** in the `java.lang.foreign` package. This API was finalized in **JDK 22 (JEP 454)** and continues to be supported in Java 27.

The two central types in this lesson of the **Off-Heap Memory and Native Code** chapter are:

- **`MemorySegment`**: a representation of a contiguous memory region with an explicit size and access scope. It can represent **on-heap** or **off-heap** memory.
- **`Arena`**: an allocator and lifecycle manager for the native memory regions it creates; it can be explicitly closed, shared across threads, or managed automatically.

The main benefit is not merely "replacing `byte[]` with faster memory." FFM provides a model that explicitly enforces **spatial bounds** (no reading/writing outside the allocated region), **temporal bounds** (no access after the scope has been closed), and **thread access rules**. These guarantees are especially important when exchanging data with native code, working with memory-mapped files, or processing large buffers with deterministic lifetimes.

Lesson objectives:

1. Distinguish between the Java heap, native memory, `MemorySegment`, and `Arena`.
2. Choose appropriately between `Arena.ofConfined()`, `ofShared()`, `ofAuto()`, and `global()`.
3. Allocate, read, and write data via `ValueLayout`, handling offsets, alignment, and byte order.
4. Manage memory with `try-with-resources` and understand errors occurring after closing an arena.
5. Work with slices, read-only views, Java arrays, and multiple threads without misusing shared mutable state.
6. Recognize practical limitations of FFM when passing pointers to native code and releasing resources.

The main examples use **stable Java 27 APIs** and do not require `--enable-preview`. They also do not require enabling native access because they only use safe allocation and read/write operations; certain other FFM operations, notably invoking native functions via the linker or reinterpreting untrusted memory addresses, are *restricted* and have separate permission requirements.

## 1. Why Care About Off-Heap Memory?

Regular objects, `byte[]`, `int[]`, `String`, and Java records are managed by the JVM on the Java heap. The garbage collector handles the lifecycle of these objects once they are no longer referenced.

```java
byte[] bytes = new byte[1024];
int[] numbers = new int[256];
```

However, some problems require operating on memory whose representation and lifecycle are better suited for native code:

- Passing a buffer or data structure to a C library via FFM.
- Explicitly controlling when a large native memory region is freed.
- Organizing binary data with fixed offsets, sizes, and byte orders.
- Mapping a file into memory for direct access to portions of its contents.
- Avoiding extra data-copying steps across layers when API contracts permit.

For example, a native library might require a pointer to a region containing 32-bit integers. You should not arbitrarily turn a memory address into a `long` and read/write at will. With FFM, you can allocate a native region and access it via a bounds-checked `MemorySegment`.

### Off-Heap Does Not Mean Zero Cost

Native memory is still **process memory**, consuming RAM or address space and capable of causing resource exhaustion. The garbage collector does not guarantee **timely** reclamation of manually allocated native memory. Developers must explicitly define who owns an arena, when it is closed, and whether any tasks are still using that memory.

Operations on `MemorySegment` also incur check overhead and may involve native allocations. Do not assume off-heap is always faster than heap; optimization decisions should be verified through profiling and benchmarks on realistic workloads.

## 2. What Is MemorySegment?

`MemorySegment` is a **sealed** interface in `java.lang.foreign` representing a contiguous region of memory.

Each segment has key properties:

| Property | Related API | Meaning |
|---|---|---|
| Size | `byteSize()` | Number of bytes within the accessible region |
| Address | `address()` | Address/location of the memory region; meaning differs between heap and native |
| Lifecycle | `scope()` | Scope determines whether the memory region is still valid |
| Accessibility | `isAccessibleBy(Thread)` | Whether a thread is permitted to access the segment |
| Read-only status | `isReadOnly()`, `asReadOnly()` | Allows disallowing writes through a view |
| Partitioning | `asSlice(...)` | Creates a sub-view with narrower spatial bounds |

There are two kinds of memory regions:

A **heap segment** is created from a Java array or a suitable buffer. For example:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

byte[] input = {10, 20, 30};
MemorySegment heap = MemorySegment.ofArray(input);

System.out.println(heap.byteSize());                 // 3
System.out.println(heap.get(ValueLayout.JAVA_BYTE, 1)); // 20
```

This is **not** off-heap: the data still resides inside the Java array. Modifying data via the segment affects the backing array.

A **native segment** can be allocated by an `Arena`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeBytes = arena.allocate(128);
    System.out.println(nativeBytes.byteSize()); // 128
}
```

A 128-byte region is allocated outside the Java heap and bound to the lifecycle of `arena`. When the `try` block finishes normally or due to an exception, `arena.close()` is called automatically.

### Three Safety Guardrails

```mermaid
flowchart TD
    A["Call get / set on MemorySegment"] --> B{"Offset and size within byteSize?"}
    B -- "No" --> X["IndexOutOfBoundsException"]
    B -- "Yes" --> C{"Scope still alive?"}
    C -- "No" --> Y["IllegalStateException"]
    C -- "Yes" --> D{"Thread allowed to access?"}
    D -- "No" --> Z["WrongThreadException"]
    D -- "Yes" --> E{"Alignment and write permission valid?"}
    E -- "No" --> F["Exception per access rules"]
    E -- "Yes" --> G["Read / write data"]
```

The diagram only illustrates **logical conditions** and does not promise the internal exception-checking order inside the JVM. For a specific operation, exceptions may also depend on layout type, read-only status, and alignment.

These checks provide stricter bounds-checked access than manually manipulating raw pointers. However, they **do not protect against all native code bugs** if the application deliberately uses restricted APIs to introduce invalid addresses or sizes into the program.

## 3. Arena: Lifecycle Owner of Native Memory

`Arena` is an interface that extends `SegmentAllocator` and implements `AutoCloseable`. An arena creates native segments and determines **when memory can be reclaimed**, along with the thread-access policy.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment first = arena.allocate(64);
    MemorySegment second = arena.allocate(32);

    System.out.println(first.byteSize());  // 64
    System.out.println(second.byteSize()); // 32
}
// Both native regions allocated through the arena are no longer valid.
```

One arena can manage **multiple segments**. Segments share the same arena scope, while distinct allocations are required not to overlap in memory. An arena is not itself a segment; `arena.allocate(...)` returns the segment describing the allocated memory.

### Four Current Arena Types

| Type | Created With | Accessible Threads | Explicit `close()` Supported? | Lifecycle |
|---|---|---|---|---|
| **Confined** | `Arena.ofConfined()` | Owner thread only | Yes, by owner | Deterministic until close |
| **Shared** | `Arena.ofShared()` | Any thread | Yes, from any thread | Deterministic until close |
| **Automatic** | `Arena.ofAuto()` | Any thread | No | GC-managed; indeterminate release time |
| **Global** | `Arena.global()` | Any thread | No | Allocated regions never freed during JVM lifetime |

For most short-lived operations, a confined arena with `try-with-resources` is the easiest to control. For tasks that genuinely need to share **the same native memory region** across threads, consider a shared arena. The other two types serve different purposes and are not general substitutes for explicit resource management.

`Arena.global()` is not a "smart memory pool": native regions allocated through it **are never freed** under this arena's contract. Therefore, do not continuously allocate with the global arena in a long-running server without a real architectural reason.

## 4. Allocating and Working with ValueLayout

Typed reads and writes on a segment use `ValueLayout`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(
        ValueLayout.JAVA_INT.byteSize(),
        ValueLayout.JAVA_INT.byteAlignment()
    );

    memory.set(ValueLayout.JAVA_INT, 0, 1234);

    int value = memory.get(ValueLayout.JAVA_INT, 0);
    System.out.println(value); // 1234
}
```

The components:

1. `JAVA_INT` describes a Java `int` value: size, alignment, and byte order.
2. `arena.allocate(bytes, alignment)` allocates a native region with sufficient bytes and alignment constraints.
3. `set(layout, offset, value)` writes the value at an **offset measured in bytes**.
4. `get(layout, offset)` reads the value with that same layout and offset.

Do not confuse **byte offset** with **element index**. To read the third element of a sequence of `int`s, the corresponding offset is `2 × 4 = 8` bytes when each `int` occupies 4 bytes.

### Using getAtIndex / setAtIndex for Homogeneous Sequences

```java
try (Arena arena = Arena.ofConfined()) {
    long count = 4;
    long bytes = Math.multiplyExact(
        count, ValueLayout.JAVA_INT.byteSize()
    );

    MemorySegment values = arena.allocate(
        bytes, ValueLayout.JAVA_INT.byteAlignment()
    );

    values.setAtIndex(ValueLayout.JAVA_INT, 0, 11);
    values.setAtIndex(ValueLayout.JAVA_INT, 1, 22);
    values.setAtIndex(ValueLayout.JAVA_INT, 2, 33);
    values.setAtIndex(ValueLayout.JAVA_INT, 3, 44);

    System.out.println(
        values.getAtIndex(ValueLayout.JAVA_INT, 2)
    ); // 33
}
```

`getAtIndex` and `setAtIndex` compute the offset from the index and layout size, making them well-suited for memory treated as an array of uniform values. Even so, this is **not** a Java array, and `MemorySegment` does not track element counts like a `List<Integer>`: you need to know the layout and valid element count.

For size calculations from untrusted input, avoid `count * elementSize`, which can overflow `long`; `Math.multiplyExact` detects overflow. You must also enforce an upper limit on allocatable memory according to the application's budget.

### Native Memory Is Zero-Initialized

Native regions allocated by standard arena factories are **zero-initialized**:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(ValueLayout.JAVA_LONG);
    System.out.println(memory.get(ValueLayout.JAVA_LONG, 0)); // 0
}
```

Do not confuse zero-initialization with guarantees about the contents of mapped files or arbitrary externally supplied addresses: they have different data sources and contracts.

## 5. Spatial Bounds, Alignment, and Byte Order

### Memory Bounds

If a segment is 8 bytes long, you cannot read an 8-byte `long` starting at offset 1:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(8, 8);

    memory.set(ValueLayout.JAVA_LONG, 0, 123L);

    // Invalid: requires 8 bytes from offset 1, exceeding byteSize.
    // long invalid = memory.get(ValueLayout.JAVA_LONG, 1);
}
```

Out-of-bounds operations are rejected (typically with `IndexOutOfBoundsException`). This is a core difference from operating on raw, unsized addresses.

### Alignment

`ValueLayout.JAVA_LONG` requires natural 8-byte alignment; `JAVA_INT` requires 4 bytes. If data lies at an offset incompatible with the layout, the operation can be rejected by alignment checks.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment bytes = arena.allocate(16, 8);

    bytes.set(ValueLayout.JAVA_LONG, 0, 100L); // valid offset

    // Do not use JAVA_LONG at offset 1 with an 8-byte alignment requirement.
    // bytes.set(ValueLayout.JAVA_LONG, 1, 200L);
}
```

For data formats that genuinely permit *unaligned* data, Java provides layouts such as `ValueLayout.JAVA_INT_UNALIGNED` or `JAVA_LONG_UNALIGNED`. Use them only when the source format requires them and performance/hardware support has been verified; **do not** use unaligned layouts to ignore a native ABI alignment bug.

### Byte Order

The `ValueLayout.JAVA_INT` and `JAVA_LONG` constants use the platform's **native byte order**. For files or protocols specifying **big-endian**, explicitly set the byte order:

```java
import java.nio.ByteOrder;

var bigEndianInt = ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment buffer = arena.allocate(
        4, ValueLayout.JAVA_INT.byteAlignment()
    );

    buffer.set(bigEndianInt, 0, 0x01020304);

    System.out.printf(
        "%02X %02X %02X %02X%n",
        Byte.toUnsignedInt(buffer.get(ValueLayout.JAVA_BYTE, 0)),
        Byte.toUnsignedInt(buffer.get(ValueLayout.JAVA_BYTE, 1)),
        Byte.toUnsignedInt(buffer.get(ValueLayout.JAVA_BYTE, 2)),
        Byte.toUnsignedInt(buffer.get(ValueLayout.JAVA_BYTE, 3))
    );
    // 01 02 03 04
}
```

Do not rely on the default byte order when reading a file or protocol with an explicitly specified endianness. **The same Java type does not guarantee the same byte layout.**

## 6. Scope and Post-close() Access Errors

Each `MemorySegment` is associated with a `MemorySegment.Scope`. The scope models **when the memory region remains valid**; `segment.scope().isAlive()` reports the current state.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

MemorySegment escaped;

try (Arena arena = Arena.ofConfined()) {
    escaped = arena.allocate(ValueLayout.JAVA_INT);
    escaped.set(ValueLayout.JAVA_INT, 0, 99);

    System.out.println(escaped.scope().isAlive()); // true
    System.out.println(escaped.get(ValueLayout.JAVA_INT, 0)); // 99
}

System.out.println(escaped.scope().isAlive()); // false

try {
    escaped.get(ValueLayout.JAVA_INT, 0);
} catch (IllegalStateException exception) {
    System.out.println("Arena is closed; segment is no longer accessible");
}
```

The Java variable `escaped` still holds a **segment descriptor object**, but the native region it references is no longer valid after closing the arena. `MemorySegment` disallows access to expired regions under its safe-access contract.

### close Is an Ownership-Significant Action

For confined/shared arenas, `close()` is not an operation that "can safely be called multiple times." The API specifies that **closing an already-closed arena throws `IllegalStateException`**.

```java
Arena arena = Arena.ofConfined();
arena.close();

// Do not call again:
// arena.close(); // IllegalStateException
```

Thus, `try-with-resources` fits when a single scope owns the arena from start to finish. Do not manually call `arena.close()` inside a `try` block assuming the automatic close at the end will be a no-op.

### isAlive Does Not Replace Concurrency Coordination

```java
if (segment.scope().isAlive()) {
    // With a shared arena, another thread could close the arena right after this check.
    useSegment(segment);
}
```

`isAlive()` is useful for diagnostics, **not as a synchronization lock** or a guarantee that a subsequent access will succeed in all cases. With a shared arena, control who is permitted to close the arena and ensure no tasks are still using the data at close time.

If a segment is being accessed concurrently by another thread, `Arena.close()` can throw `IllegalStateException` in certain situations per the API. Do not rely on always being able to close a shared arena in the middle of a long-running native operation.

## 7. Confined Arena: Only the Owner Thread May Access

`Arena.ofConfined()` creates an arena with one **owner thread**: the thread that created it. Only that thread is allowed to allocate, access segments bound to the arena, and close the arena under the contract.

```java
import java.lang.WrongThreadException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(ValueLayout.JAVA_INT);
    data.set(ValueLayout.JAVA_INT, 0, 42);

    Thread other = Thread.ofVirtual().start(() -> {
        try {
            data.get(ValueLayout.JAVA_INT, 0);
        } catch (WrongThreadException exception) {
            System.out.println("Not the owner thread");
        }
    });

    other.join(); // Owner waits so the example finishes cleanly.
}
```

`WrongThreadException` resides in `java.lang` and specifically indicates a violation of thread confinement; it is not an `SQLException` or arbitrary native protocol error.

Note: **thread identity** is what matters, not which CPU or OS thread it currently runs on. If a virtual thread creates a confined arena, subsequent mounts on different carrier threads still belong to **the same Java Thread**, so it does not automatically violate access rights. A different virtual thread, however, is not the owner.

### When Is a Confined Arena Appropriate?

- A short method allocates a buffer, processes it, and returns an **independent Java value**.
- A synchronous native call executes entirely on the current thread.
- Processing binary structures without needing to share memory across threads.
- Cases where you want native memory freed immediately upon task completion.

If you need to return results outside the arena's scope, convert them into Java-owned data such as `byte[]`, `String`, a `record`, or primitive values **before the arena closes**. Never directly return a native segment from a method that has closed its arena.

## 8. Shared Arena: Multi-Threaded Access, but Data Is Not Automatically Thread-Safe

`Arena.ofShared()` allows different threads to access segments and allows any thread to close the arena. It is the appropriate choice when native memory genuinely needs to be used across multiple tasks.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.Executors;

try (Arena arena = Arena.ofShared();
     var executor = Executors.newVirtualThreadPerTaskExecutor()) {

    MemorySegment data = arena.allocate(
        4L * ValueLayout.JAVA_LONG.byteSize(),
        ValueLayout.JAVA_LONG.byteAlignment()
    );

    var first = executor.submit(() -> {
        data.setAtIndex(ValueLayout.JAVA_LONG, 0, 10L);
        data.setAtIndex(ValueLayout.JAVA_LONG, 1, 20L);
    });

    var second = executor.submit(() -> {
        data.setAtIndex(ValueLayout.JAVA_LONG, 2, 30L);
        data.setAtIndex(ValueLayout.JAVA_LONG, 3, 40L);
    });

    first.get();
    second.get();

    long sum = 0L;
    for (int i = 0; i < 4; i++) {
        sum += data.getAtIndex(ValueLayout.JAVA_LONG, i);
    }
    System.out.println(sum); // 100
}
```

The two tasks write to **non-overlapping parts**. `Future.get()` lets the caller wait for both results, thereby avoiding closing the arena before the write tasks finish. The resource declaration order in the example also ensures the executor is closed before the arena when leaving the block.

**A shared arena does not mean all operations on its contents are atomic or synchronized.** If two threads modify the same `int` or `long` slot without synchronization, a data race can still occur. For concurrent access to the same location, use a `VarHandle` with suitable access modes or an explicit synchronization mechanism per the Java Memory Model.

To reduce risk, design **non-overlapping partitions**, separate data ownership per task, or make data read-only before sharing.

### Lifetime Scope Must Encompass All Tasks

Architecturally incorrect:

```java
MemorySegment createAndReturn() {
    try (Arena arena = Arena.ofShared()) {
        return arena.allocate(1024);
    }
}
// The returned segment has already expired; the caller cannot use it.
```

Better is to let **the caller manage the arena**:

```java
MemorySegment allocateBuffer(Arena arena) {
    return arena.allocate(1024);
}

try (Arena arena = Arena.ofShared()) {
    MemorySegment result = allocateBuffer(arena);
    // Use result and wait for subtasks before closing the arena.
}
```

When an API receives a caller-owned `Arena`, it should not close the arena itself unless the ownership contract explicitly states so. This rule is just like managing transactions, connections, or file handles: **whoever owns the resource is responsible for closing it**.

## 9. Automatic Arena: GC-Driven Lifecycle

`Arena.ofAuto()` creates an arena whose associated native regions are managed by tracking reachability.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

MemorySegment data = Arena.ofAuto().allocate(ValueLayout.JAVA_INT);

data.set(ValueLayout.JAVA_INT, 0, 123);
System.out.println(data.get(ValueLayout.JAVA_INT, 0)); // 123
```

In this example, Java keeps the native region valid while the required scope/segment remains reachable per the contract. Once the arena and its associated segments become unreachable, the GC can reclaim the memory **at an indeterminate time**.

Key distinctions:

- Automatic arenas **do not support `close()`**: calling `close` throws `UnsupportedOperationException`.
- Although try-with-resources is not required, it **does not provide deterministic release timing**.
- Accessible from multiple threads, though shared data must still be coordinated properly.
- Holding live references too long can cause native memory to accumulate even when the Java heap looks small.

Do not use `Arena.ofAuto()` as a "quick fix" when a library requires a native buffer to be released immediately after a transaction ends. When deterministic release timing is needed, `ofConfined` or `ofShared` is usually clearer.

## 10. Global Arena: Unbounded Lifecycle

`Arena.global()` provides an arena with **global scope**:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

MemorySegment globalData = Arena.global().allocate(64);
```

The segment can be accessed from any thread, but native memory allocated this way **is not freed** under the arena's contract during application execution.

Therefore:

- Do not use the global arena for temporary per-request buffers.
- Do not put `Arena.global()` into a try-with-resources block: `close()` throws `UnsupportedOperationException`.
- Consider it only when the lifetime genuinely needs to span the entire application, allocation size is strictly bounded, and the team accepts that cost.

**Global scope is not a solution to "already closed" errors.** It removes the arena's temporal limit in exchange for accepting that allocated regions are never automatically freed. If a segment expires too early, fix the **ownership/lifetime model**, rather than moving every allocation to global.

## 11. Slice: Dividing Memory Without Copying

A `MemorySegment` can create a **sub-view** via `asSlice(offset, byteSize)`.

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment block = arena.allocate(16, 4);
    MemorySegment secondInt = block.asSlice(4, 4);

    secondInt.set(ValueLayout.JAVA_INT, 0, 77);

    System.out.println(
        block.get(ValueLayout.JAVA_INT, 4)
    ); // 77
}
```

`secondInt` and `block` point to **the same backing memory** at the corresponding byte range. Changes via the slice are reflected through the original segment and vice versa.

```text
block:       [ byte 0..3 ][ byte 4..7 ][ byte 8..11 ][ byte 12..15 ]
                          ^----------^
secondInt:                [ byte 0..3 ]
```

A slice:

- Has its own `byteSize` and offset; you cannot read beyond the slice's bounds.
- Inherits the **scope and temporal limits** of the original segment.
- Does not keep the native memory alive after the owning arena closes.
- Does not copy data or isolate thread ownership.

```java
MemorySegment slice;
try (Arena arena = Arena.ofConfined()) {
    MemorySegment original = arena.allocate(16);
    slice = original.asSlice(4, 4);
}

// slice.get(ValueLayout.JAVA_BYTE, 0);
// IllegalStateException: owning memory has expired.
```

If an independent copy is needed, allocate a target region in another arena with a suitable lifetime and copy the data over, or copy into a Java array.

## 12. Read-Only Views and Copying Data

### asReadOnly Does Not Create a Copy

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment writable = arena.allocate(ValueLayout.JAVA_INT);
    writable.set(ValueLayout.JAVA_INT, 0, 50);

    MemorySegment view = writable.asReadOnly();

    System.out.println(view.get(ValueLayout.JAVA_INT, 0)); // 50
    System.out.println(view.isReadOnly());                 // true

    // view.set(ValueLayout.JAVA_INT, 0, 60);
    // IllegalArgumentException: read-only view.
}
```

A read-only view remains backed by **the same memory region**. If another writable view exists, the underlying data can still change. Thus, a read-only view is **not** equivalent to an immutable snapshot of the contents.

### Copying into Native Memory with a Different Lifetime

```java
MemorySegment copy;

try (Arena longerLived = Arena.ofShared()) {
    copy = longerLived.allocate(8);

    try (Arena shortLived = Arena.ofConfined()) {
        MemorySegment source = shortLived.allocate(8);
        source.set(ValueLayout.JAVA_LONG, 0, 123L);

        copy.copyFrom(source);
    }

    System.out.println(copy.get(ValueLayout.JAVA_LONG, 0)); // 123
}
```

Here the destination region is allocated in an arena that stays alive after the source has expired. `copyFrom` copies **bytes**; it does not convert byte order, does not know native structure layout, and requires the destination to be large enough. For partial copies, `MemorySegment.copy(src, srcOffset, dst, dstOffset, bytes)` allows specifying exact byte ranges.

For data containing **addresses/pointers**, copying bytes does not automatically extend the lifetime of the memory the pointer points to. That is a separate native interop ownership issue; you must control the lifetime of **both the object holding the pointer and the data pointed to**.

## 13. From Java Arrays and ByteBuffers to MemorySegment

### Using MemorySegment.ofArray

```java
int[] values = {3, 5, 7};

MemorySegment heap = MemorySegment.ofArray(values);
heap.setAtIndex(ValueLayout.JAVA_INT, 1, 99);

System.out.println(values[1]); // 99
```

This segment **is a heap segment**, whose backing memory still lies inside the `values` array. It differs from `arena.allocate(...)`, which creates native memory. This distinction matters when a native function requires a **native memory address** and cannot directly accept an abstract pointer to a JVM heap array.

### asByteBuffer for NIO-Based APIs

```java
import java.nio.ByteBuffer;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeBytes = arena.allocate(8);
    ByteBuffer buffer = nativeBytes.asByteBuffer();

    buffer.put(0, (byte) 0x2A);

    System.out.println(
        nativeBytes.get(ValueLayout.JAVA_BYTE, 0)
    ); // 42
}
```

`asByteBuffer()` lets you use the memory region through the `ByteBuffer` API. It does not copy the entire contents and still respects the original segment's **scope**; accessing the buffer after the arena closes can fail.

`ByteBuffer` has an `int`-bounded size limit, whereas `MemorySegment.byteSize()` is a `long`. Do not convert a very large region into a `ByteBuffer` without checking size limits.

Use `MemorySegment.ofBuffer(buffer)` when wrapping an existing buffer; understand whether that buffer is heap or direct and who owns its memory. Avoid layering views until it is unclear which resource governs the lifetime.

## 14. C Strings and Off-Heap Character Data

Many native functions accept a C-style string: bytes encoded in a specific charset with a **zero terminator byte**.

Java 27 provides `SegmentAllocator.allocateFrom(String)`, which defaults to UTF-8 encoding and creates a zero-terminated C string:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment cString = arena.allocateFrom("Xin chào");

    String decoded = cString.getString(0);
    System.out.println(decoded); // Xin chào
}
```

Do not calculate C string size using `javaString.length() + 1`: `String.length()` counts **UTF-16 code units**, while UTF-8 can require multiple bytes per Unicode character. The byte count depends on encoding and terminator.

If a C library requires a different charset or passes data length separately, use an appropriate overload such as `allocateFrom(String, Charset)` or a binary codec with an explicit contract. Do not arbitrarily pass data containing zero bytes into a null-terminated C string API and expect bytes after the zero byte to be preserved when read as a C string.

For a **binary** payload, do not use `getString` as a general decoder; read/write bytes with an explicit length, or use `getString(offset, charset, byteLength)` when it is genuinely character data with a known encoding.

## 15. MemoryLayout and Data Structures

When memory represents not just a single number but a **sequence** or **multi-field structure**, `MemoryLayout` describes the data shape.

### SequenceLayout

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    var layout = MemoryLayout.sequenceLayout(
        3, ValueLayout.JAVA_INT
    );

    MemorySegment data = arena.allocate(layout);

    data.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
    data.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
    data.setAtIndex(ValueLayout.JAVA_INT, 2, 30);

    System.out.println(data.byteSize()); // 12
}
```

`SequenceLayout` stores the element count and each element's layout. To work with multiple fields, you can use `MemoryLayout.structLayout(...)`, name each field, and derive a `VarHandle` from a layout path.

### With C Structs, Follow the Native ABI

In pure Java examples, `ValueLayout.JAVA_*` constants use Java type sizes. However, an **actual C struct** depends on the platform ABI: padding, alignment, C `long` size, pointer representation, endianness, and native compiler specifics.

Do not assume `ValueLayout.JAVA_LONG` is always equivalent to C `long` across all OSes/architectures. When integrating FFM with a native library, determine layouts from the **actual ABI and headers**; you can consult `Linker.nativeLinker().canonicalLayouts()` or an appropriate header-based binding generator.

This lesson focuses on **memory lifecycle**. Defining complex layouts and downcalls/upcalls to C libraries requires dedicated coverage with per-platform testing.

## 16. File Memory Mapping Is Also Governed by Arena Lifecycle

Memory segments do not come only from `arena.allocate`. Java 27 supports mapping a portion of a file as a `MemorySegment` via the `FileChannel.map(..., Arena)` overload:

```java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void printFirstByte(Path file) throws IOException {
    try (var channel = FileChannel.open(file, StandardOpenOption.READ);
         var arena = Arena.ofConfined()) {

        long length = channel.size();

        if (length == 0) {
            return;
        }

        MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            length,
            arena
        );

        System.out.println(
            Byte.toUnsignedInt(mapped.get(ValueLayout.JAVA_BYTE, 0))
        );
    }
}
```

This snippet only **reads one byte** without creating files or modifying data. `mapped` is a native/mapped segment whose lifecycle is bound to the arena. When the arena is closed successfully, the mapping is released per the contract.

Important distinctions:

- `FileChannel.close()` closes the file channel, while the **memory-mapping lifecycle** is controlled by the passed-in arena.
- With `READ_ONLY`, the mapped segment does not permit writes.
- A file can be modified or truncated by another process, causing memory-mapped region accesses to fail even if the initial offset was in range.
- Mapping a file does not guarantee the entire file is loaded into RAM, nor does it guarantee the data is snapshotted separately from the OS.

This applies directly in Java 27 without relying on unsupported unmapping workarounds from older APIs. For sensitive data or files that may change unexpectedly, add appropriate synchronization and file-protection policies.

## 17. Relation to Calling Native Functions: Limits of the Safety Boundary

FFM also covers **foreign functions** via `Linker`, `SymbolLookup`, and `FunctionDescriptor`. When passing a `MemorySegment` as a data region to a native function, clearly separate the layers of responsibility:

```text
Java code
   |
   | MemorySegment: byteSize + scope + thread access
   v
FFM downcall
   |
   | C ABI, pointer, native library behavior
   v
Native function
```

FFM can verify **liveness** and segment safety conditions on the Java side; it **cannot prove** that an arbitrary C function will:

- Not retain the pointer after Java closes the arena.
- Not read more bytes than you allocated.
- Not modify data that Java considers read-only.
- Not allocate or free memory owned by another party.
- Not invoke a Java callback after the associated callback's lifetime has ended.

If a C API retains a pointer for **asynchronous** use, never allocate the buffer from a confined arena scoped to a single call and close it immediately after the downcall. You need a memory-ownership model that lasts until native code confirms it no longer uses the pointer.

### Native Access Permission

*Restricted* FFM operations (such as certain linker/downcall forms or `MemorySegment.reinterpret`) require native access permission for the calling module. Applications on the classpath can use a flag like:

```shell
java --enable-native-access=ALL-UNNAMED -cp app.jar demo.NativeApp
```

This is **merely an example of enabling permission** for an audited native application; it is not required for the basic `MemorySegment` allocation/read/write programs in this lesson. For modular applications, permission can be granted to **specific named modules** instead of all unnamed modules.

Do not treat `--enable-native-access` as a mechanism that automatically "fixes" segment access errors after `close` or on the wrong owner thread. Native access permission does not waive lifetime and access-control contracts.

## 18. Complete Example: Proper Allocation, Slicing, Closing, and Sharing

The following `ArenaMemoryDemo` program demonstrates two phases:

1. **Confined arena**: creates an array of four integers, uses a slice to modify a portion, computes the sum, and verifies the segment cannot be used after the arena closes.
2. **Shared arena**: two virtual threads write to **two disjoint index ranges**, awaiting completion via `Future` before closing the arena.

The example does not call C, does not use `reinterpret`, and does not require special native access permissions.

Save to `ArenaMemoryDemo.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.Executors;

public class ArenaMemoryDemo {

    private static final ValueLayout.OfInt INT = ValueLayout.JAVA_INT;
    private static final ValueLayout.OfLong LONG = ValueLayout.JAVA_LONG;

    private static int sumInts(MemorySegment segment, int count) {
        int result = 0;
        for (int i = 0; i < count; i++) {
            result = Math.addExact(
                result, segment.getAtIndex(INT, i)
            );
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        MemorySegment expired;

        try (Arena confined = Arena.ofConfined()) {
            long byteCount = Math.multiplyExact(4L, INT.byteSize());
            MemorySegment data = confined.allocate(
                byteCount, INT.byteAlignment()
            );

            for (int index = 0; index < 4; index++) {
                data.setAtIndex(INT, index, (index + 1) * 10);
            }

            // Last two elements; slicing neither allocates nor copies data.
            MemorySegment tail = data.asSlice(
                2L * INT.byteSize(),
                2L * INT.byteSize()
            );
            tail.setAtIndex(INT, 0, 99);

            System.out.println("Bytes: " + data.byteSize());
            System.out.println("Third element: "
                + data.getAtIndex(INT, 2));
            System.out.println("Sum: " + sumInts(data, 4));

            expired = data;
            System.out.println(
                "Scope alive: " + expired.scope().isAlive()
            );
        }

        System.out.println(
            "Scope after close: " + expired.scope().isAlive()
        );
        try {
            expired.getAtIndex(INT, 0);
        } catch (IllegalStateException exception) {
            System.out.println("Blocked access to expired memory");
        }

        try (Arena shared = Arena.ofShared();
             var executor = Executors.newVirtualThreadPerTaskExecutor()) {

            MemorySegment data = shared.allocate(
                4L * LONG.byteSize(),
                LONG.byteAlignment()
            );

            var first = executor.submit(() -> {
                data.setAtIndex(LONG, 0, 100L);
                data.setAtIndex(LONG, 1, 200L);
            });

            var second = executor.submit(() -> {
                data.setAtIndex(LONG, 2, 300L);
                data.setAtIndex(LONG, 3, 400L);
            });

            first.get();
            second.get();

            long sum = 0;
            for (int index = 0; index < 4; index++) {
                sum = Math.addExact(
                    sum, data.getAtIndex(LONG, index)
                );
            }

            System.out.println("Shared sum: " + sum);
        }
    }
}
```

Compile and run with JDK 27:

```shell
javac --release 27 ArenaMemoryDemo.java
java ArenaMemoryDemo
```

Expected output:

```text
Bytes: 16
Third element: 99
Sum: 169
Scope alive: true
Scope after close: false
Blocked access to expired memory
Shared sum: 1000
```

**Output explanation:** in the confined arena, the initial values are `[10, 20, 30, 40]`; the slice changes the third element to `99`, making the sum `169`. When `try` finishes, the scope is no longer alive and `getAtIndex` is rejected. In the shared arena, two tasks write to non-overlapping indices `[0,1]` and `[2,3]`, and the caller waits for both tasks to complete before reading the sum.

**What the example does not test:** C library interaction, differing ABIs, native drivers outside the JVM, access permissions for restricted methods, and actual performance. Those require dedicated tests when an application integrates real native code.

## 19. Choosing a Memory Ownership Model per Task

A maintainable design does not start by picking the "fastest" arena, but by asking: **who owns this data and until when must it live?**

| Scenario | Typically Appropriate Arena | Why |
|---|---|---|
| Creating a buffer for a synchronous method, process and discard | `ofConfined()` | Local lifetime, deterministic release |
| A dedicated task not sharing memory with other tasks | `ofConfined()` inside that task | Easy owner-thread control |
| Multiple threads reading a shared data region | `ofShared()` | Multi-threaded access and explicit close |
| Multiple threads writing disjoint regions of a buffer | `ofShared()` | Supports other threads; still requires coordinated close |
| Data kept until unreachable, without fixed release time | `ofAuto()` | Automatic GC-driven lifetime |
| Structure truly having application-wide lifetime and small controlled budget | `global()` | Accepts no release until JVM termination |
| Native library retaining pointer after the current call | Arena scoped to match native contract | Do not close before native finishes using it |
| File mapping for a processing session | `ofConfined()` or `ofShared()` | Controls unmap timing |

### Expressing Ownership in APIs

**Pattern 1 — Caller provides the arena:**

```java
MemorySegment prepare(Arena arena) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
    segment.set(ValueLayout.JAVA_INT, 0, 42);
    return segment;
}
```

The contract should state clearly: the caller **must keep the arena alive** while using the segment. `prepare` does not close the arena itself.

**Pattern 2 — Method runs a task and manages its own arena:**

```java
int compute() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment memory = arena.allocate(ValueLayout.JAVA_INT);
        memory.set(ValueLayout.JAVA_INT, 0, 42);
        return memory.get(ValueLayout.JAVA_INT, 0);
    }
}
```

The method returns an independent `int`, so the caller does not need to know about native memory lifecycles.

**Pattern 3 — Resource object managing an arena:**

If a business object genuinely owns a native region across multiple methods, you can design a wrapper implementing `AutoCloseable` that stores the `Arena` and `MemorySegment` and provides `close()` per contract. In this case, specify clearly: whether multiple closes are allowed, whether post-close calls are prevented, which threads may use the data, and how to avoid leaking the segment outside the wrapper.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning a segment from a method that closed the arena | `IllegalStateException` when caller accesses it | Return an independent Java value or transfer ownership explicitly |
| Using `Arena.global()` for every request | Unreleased native memory accumulates | Use a closeable arena per request/task |
| Choosing `ofAuto()` when immediate release is required | No control over when GC reclaims | Choose confined/shared arena and close it |
| Accessing a confined segment from another thread | `WrongThreadException` | Stay on owner thread or use a shared arena |
| Using a shared arena and assuming writes are thread-safe | Data races and wrong results | Partition into disjoint slices or synchronize |
| Closing the arena while tasks are still running | Expired segment, access/close errors | Wait for all tasks to complete before closing |
| Calling `close()` a second time | `IllegalStateException` | Use try-with-resources, manage ownership |
| Calling `close()` on auto/global arena | `UnsupportedOperationException` | Do not close these arena types |
| Thinking `asSlice` copies data | New view still shares backing memory | Allocate and copy if a snapshot is needed |
| Using a read-only view and assuming backing memory is immutable | Other views can still write | Design ownership and protect all writable aliases |
| Confusing index with byte offset | Reading wrong position or out-of-bounds | Use `getAtIndex` for homogeneous sequences |
| Failing to check alignment/endianness | Access error or wrong binary contents | Declare layouts matching the exact format |
| Allocating size computed from unbounded input | Native memory exhaustion or overflow | Enforce budgets, use `Math.multiplyExact` |
| Passing a C pointer to native code and closing the arena too early | Native use-after-free, potential crash | Keep memory alive per native contract |
| Using `reinterpret` to bypass bounds checks | Can corrupt memory or crash JVM | Use restricted APIs only when truly needed and verified |
| Assuming off-heap is always faster | Misguided optimization, added cost | Profile and benchmark on realistic workloads |

### Beware of Raw Pointers and reinterpret

`MemorySegment.ofAddress(long)` creates a segment from an address without **automatically proving** that the address points to valid memory. `reinterpret` operations can assign a new size to a native segment and are classified as restricted because misusing them can read or write memory not actually owned.

Do not use these operations as a "band-aid" for `IndexOutOfBoundsException` or `IllegalStateException`. When interfacing with native libraries, know the exact provenance, size, alignment, and lifetime of every pointer.

## 21. Pre-Production Checklist for Native Memory

1. **Is off-heap truly needed?** Would `byte[]`, `ByteBuffer`, or a simple Java model suffice?
2. **Who owns the memory?** Which API allocates, and which API is allowed to close?
3. **Is the lifetime clear?** Per method, per request, per session, or process-wide?
4. **Is multi-threaded access needed?** Confined or shared? Is any data written concurrently?
5. **Do asynchronous tasks retain pointers?** When has native code truly finished using them?
6. **Have byte sizes been calculated and checked for overflow?**
7. **Is the layout correct?** Size, alignment, byte order, and C ABI.
8. **Are there slice/view aliases?** Is it clear they do not create copies?
9. **Are restricted operations used?** Requires native-access permissions and crash/memory-corruption risk review.
10. **Is there a native memory budget?** Heap metrics do not reflect all native allocations.
11. **Is cleanup handled on failure?** `try-with-resources` for closeable arenas and native cleanup mechanisms.
12. **Have lifecycle failures been tested?** Post-close access, wrong-thread access, invalid offsets, cross-thread close, extreme input sizes.
13. **Has mmap been evaluated?** Could the file be modified or truncated while mapped?
14. **Are there integration tests per OS/architecture?** Native ABIs vary across platforms.
15. **Has real performance been measured?** Do not speculate based solely on the "off-heap" label.

## 22. Hands-On Exercises

### Exercise 1 — Allocating a Single Integer

Create a confined arena, allocate a segment large enough for one `JAVA_LONG`, write `2027L`, and read it back. When exiting the `try` block, what happens to the memory?

### Exercise 2 — Off-Heap Integer Array

Create a native segment holding 6 `int` values using `getAtIndex` and `setAtIndex`: `[2, 4, 6, 8, 10, 12]`. Compute the sum and inspect `byteSize()`. Why can't you call `getAtIndex(JAVA_INT, 6)`?

### Exercise 3 — Slices and Aliases

Create a segment containing four numbers `[1, 2, 3, 4]`. Take a slice covering the middle two numbers. When writing `99` to the first element of the slice, what happens to the original segment? Can the slice still be used after the arena closes?

### Exercise 4 — Confined Arena and Virtual Threads

A first virtual thread creates `Arena.ofConfined()`, then sends the `MemorySegment` to a second virtual thread. The second thread calls `get`. What exception can occur? How can this be fixed while maintaining proper ownership?

### Exercise 5 — Shared Arena

Two tasks need to read a shared region, and neither task writes. Choose the appropriate arena type and explain how to guarantee the arena is not closed before both tasks finish.

### Exercise 6 — Automatic Arena

Why is `Arena.ofAuto()` unsuitable for the requirement "immediately free 100 MB of native memory as soon as file processing finishes"? When can an automatic arena still be useful?

### Exercise 7 — Byte Order

A file format stores 32-bit integers in **big-endian**. Use `ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN)` to read the value accurately from a segment and explain why default `JAVA_INT` should not be used for cross-platform data exchange.

### Exercise 8 — Memory-Mapped File

Write a method that opens a file in READ mode, maps it using `FileChannel.map(READ_ONLY, 0, size, arena)`, reads the first byte if the file is non-empty, and releases the mapping via the arena lifecycle.

### Exercise 9 — Native Pointer Retained After Call

A C library accepts a pointer and stores it to write data 5 seconds later. Why is passing a segment from a confined arena and closing it right after the call unsafe? How must the lifetime model change?

### Exercise 10 — Identify the Bug

Given:

```java
MemorySegment memory;
try (Arena arena = Arena.ofConfined()) {
    memory = arena.allocate(4);
    memory.set(ValueLayout.JAVA_INT, 0, 123);
}
System.out.println(memory.get(ValueLayout.JAVA_INT, 0));
```

Predict what happens and rewrite the program to print `123` without accessing expired memory.

### Suggested Solutions

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

// Exercise 1.
try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(ValueLayout.JAVA_LONG);
    data.set(ValueLayout.JAVA_LONG, 0, 2027L);
    System.out.println(data.get(ValueLayout.JAVA_LONG, 0)); // 2027
}

// Exercise 2.
try (Arena arena = Arena.ofConfined()) {
    MemorySegment array = arena.allocate(
        6L * ValueLayout.JAVA_INT.byteSize(),
        ValueLayout.JAVA_INT.byteAlignment()
    );

    int sum = 0;
    for (int i = 0; i < 6; i++) {
        int value = (i + 1) * 2;
        array.setAtIndex(ValueLayout.JAVA_INT, i, value);
        sum += array.getAtIndex(ValueLayout.JAVA_INT, i);
    }

    System.out.println(sum);              // 42
    System.out.println(array.byteSize()); // 24
}

// Exercise 7.
var beInt = ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(4, 4);
    data.set(beInt, 0, 0x01020304);
    System.out.println(data.get(beInt, 0)); // 16909060
}

// Exercise 10: read before the arena closes.
try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(ValueLayout.JAVA_INT);
    memory.set(ValueLayout.JAVA_INT, 0, 123);
    System.out.println(memory.get(ValueLayout.JAVA_INT, 0)); // 123
}
```

**Exercise 3 Answer:** the slice shares memory with the original segment; modifying the slice updates the corresponding portion of the original. When the arena closes, both expire.

**Exercise 4 Answer:** `WrongThreadException`; you can keep operations on the owner thread and return independent Java data, or design a shared arena if cross-thread access is genuinely required.

**Exercise 5 Answer:** `Arena.ofShared()`, wait on `Future.get()` or a task-coordination mechanism before closing; if only reading, there are no write conflicts, though lifetime must still be controlled.

**Exercise 6 Answer:** automatic arenas do not support explicit `close`; reclamation depends on reachability/GC. Confined/shared arenas are better suited for deterministic cleanup.

**Exercise 8 Answer:** use the same `printFirstByte(Path)` pattern from Section 16 and keep the mapping within the live scope of the arena.

**Exercise 9 Answer:** native code can hold a pointer to freed memory, causing severe errors. The arena must remain alive until native code confirms it no longer uses the pointer; a completion protocol and clear ownership are needed.

## 23. Conclusion

In Java 27, `MemorySegment` and `Arena` are the two cornerstones of the FFM API for working with on-heap/off-heap memory under a well-defined boundary model. A segment describes a byte region and provides access operations checked for size, scope, thread confinement, and alignment. An arena provides allocation and controls the lifecycle of the native regions it owns.

The single most important rule is: **native memory must remain alive for the entire time any Java task or native code can access it**. For local tasks, prefer a confined arena in `try-with-resources`. For data shared across threads, use a shared arena with proper synchronization. Automatic arenas have indeterminate release times; global arenas never free allocated regions. Slices, read-only views, and `ByteBuffer` views neither create independent copies nor extend lifetimes.

FFM is a modern, stable API in Java 27, yet programming with native memory still demands careful analysis of ownership, ABI, cancellation, asynchronous flows, and resource budgets. Test both valid conditions and **wrong-thread, out-of-bounds, and post-close accesses**.

## References

- [Java SE 27 API — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): arena types, allocation, close, and thread confinement.
- [Java SE 27 API — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): heap/native segments, byteSize, access, slicing, read-only views, copying, and liveness.
- [Java SE 27 API — MemorySegment.Scope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.Scope.html): isAlive and scope types.
- [Java SE 27 API — SegmentAllocator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SegmentAllocator.html): allocate and allocateFrom for primitives, strings, and arrays.
- [Java SE 27 API — ValueLayout](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html): size, alignment, endianness, and primitive layouts.
- [Java SE 27 API — MemoryLayout](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html): sequence, struct, and layout paths.
- [Java SE 27 API — WrongThreadException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/WrongThreadException.html): error on access from a disallowed thread.
- [Java SE 27 API — FileChannel](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/FileChannel.html): map overload returning a MemorySegment with an Arena.
- [Oracle Java SE 27 — Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html): official guide on allocating, reading/writing, and releasing.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): finalizing the FFM API in JDK 22 and the API's safety/performance goals.
