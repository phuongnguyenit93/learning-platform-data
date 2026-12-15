# Differences in Atomic Access on Heap Buffers and Aligned Memory Regions

When multiple threads concurrently read or update a value stored in a byte region, sharing a single `ByteBuffer` is not enough to guarantee atomic operations. The ability to use `VarHandle` with modes such as `compareAndSet`, `getAndAdd`, or `getVolatile` depends on the type of memory region and the alignment of the accessed address.

An important point is distinguishing three cases: heap `ByteBuffer`, direct `ByteBuffer`, and `MemorySegment` of the Foreign Function & Memory API (FFM). A heap `ByteBuffer` view VarHandle supports only plain access; a direct buffer can support atomic operations if the address is aligned; and `MemorySegment` enforces alignment rules for both heap and native memory and can support atomic operations on a heap segment if the backing array provides sufficient alignment.

The FFM API became an official API in Java 22 under JEP 454. Therefore, examples in this article use the stable API on JDK 22 and later, including Java 23 and JDK 27; `--enable-preview` is not required.

## 1. Distinguishing Plain Access and Atomic Access

`VarHandle` provides multiple access modes for the same variable:

| Group | Examples | Meaning |
| --- | --- | --- |
| Plain | `get`, `set` | Ordinary read/write, creates no synchronization relationship between threads |
| Opaque | `getOpaque`, `setOpaque` | Bitwise atomic read/write with consistent ordering for the same variable, without establishing full acquire/release relationships |
| Acquire/release | `getAcquire`, `setRelease` | Establishes memory ordering in the read-after or write-before direction |
| Volatile | `getVolatile`, `setVolatile` | Has volatile memory semantics and a total order among volatile accesses |
| Atomic update | `compareAndSet`, `compareAndExchange`, `getAndSet` | Conditional atomic update or value replacement |
| Numeric atomic update | `getAndAdd`, `getAndAddAcquire`, `getAndAddRelease` | Atomic addition/subtraction on supported types |
| Bitwise atomic update | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` | Atomic bit updates on supported types |

Do not equate `get`/`set` with `compareAndSet`. A plain read or write does not form an atomic read-modify-write operation. When multiple threads increment a counter concurrently, the `value = get(); set(value + 1)` pattern can lose updates: two threads can read the same stale value and then write the same new value.

Example of a race condition:

```java
VarHandle intView = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());
ByteBuffer buffer = ByteBuffer.allocate(4);
intView.set(buffer, 0, 10);

// Two threads concurrently execute this read/update section:
int current = (int) intView.get(buffer, 0);
intView.set(buffer, 0, current + 1);
```

If the initial value is `10`, both threads can read `10` and both write `11`; the final result increments by only one despite two updates. Use an atomic access mode such as `getAndAdd` or `compareAndSet` to combine the read and update into an indivisible operation.

Atomicity and memory ordering are two related but distinct properties. An operation can be atomic without providing the full data-publication ordering required. Choose an access mode matching the program's synchronization protocol; do not use plain access for data coordinated across multiple threads.

## 2. Heap `ByteBuffer`: Only Plain `get` and `set`

`MethodHandles.byteBufferViewVarHandle(...)` creates a `VarHandle` to view bytes in a `ByteBuffer` as `short`, `char`, `int`, `long`, `float`, or `double` elements.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

VarHandle intView = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());

ByteBuffer heapBuffer = ByteBuffer.allocate(16);
intView.set(heapBuffer, 0, 100);          // plain set: supported
int value = (int) intView.get(heapBuffer, 0); // plain get: supported
```

For a heap `ByteBuffer`, accesses through a view VarHandle are always treated as unaligned. Consequently, only the two access modes `get` and `set` are supported. Calling `getVolatile`, `setVolatile`, `compareAndSet`, `getAndAdd`, or other modes throws `IllegalStateException`.

```java
try {
    intView.compareAndSet(heapBuffer, 0, 100, 101);
} catch (IllegalStateException ex) {
    System.out.println("Heap ByteBuffer view does not support atomic mode");
}
```

This holds true even when the index is a multiple of 4 or 8. A heap `ByteBuffer` view VarHandle provides no mechanism to assert an aligned physical address for a multi-byte access; it cannot be turned into an atomic handle simply by choosing an appropriate index.

`MethodHandles.byteArrayViewVarHandle(...)` has a similar limitation: it supports only plain `get` and `set`; other access modes throw `UnsupportedOperationException`. If atomic updates are needed on a `byte[]` viewed as numeric data, consider moving the data into a structure with appropriate alignment or using an FFM `MemorySegment` with a suitable backing array and layout.

The `ByteBuffer.getInt(index)` and `putInt(index, value)` methods are also ordinary binary data read/write operations; they do not provide compare-and-set or atomic read-modify-write.

Additional note: the index passed to `byteBufferViewVarHandle` is a **byte index**, not an `int` element index. The `ByteOrder` passed to the factory determines how bytes are assembled into values; do not assume it automatically inherits the buffer's current byte order. If the buffer is read-only, write operations can also throw `ReadOnlyBufferException`; accessing beyond limit throws `IndexOutOfBoundsException`.

## 3. Direct `ByteBuffer`: Atomicity Depends on Actual Alignment

For a direct buffer, the address of the native memory region can be inspected. An access position may be aligned or misaligned depending on the base address and byte index.

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

VarHandle intView = MethodHandles.byteBufferViewVarHandle(
        int[].class, ByteOrder.nativeOrder());

ByteBuffer direct = ByteBuffer.allocateDirect(64);
ByteBuffer aligned = direct.alignedSlice(Integer.BYTES);

if (aligned.alignmentOffset(0, Integer.BYTES) != 0) {
    throw new IllegalStateException("Buffer slice is not int-aligned");
}

boolean changed = intView.compareAndSet(aligned, 0, 0, 1);
System.out.println("Updated: " + changed);
```

`alignedSlice(Integer.BYTES)` creates a view sharing the original memory but with its start and limit rounded to 4-byte alignment. `alignmentOffset(0, Integer.BYTES)` returns `0` when the address at byte index `0` is properly aligned for `int`. If another position needs checking, check that exact byte index:

```java
boolean alignedForLong = direct.alignmentOffset(index, Long.BYTES) == 0;
```

`unitSize` of `alignmentOffset` must be a power of 2. On a non-direct buffer, `alignmentOffset(index, unitSize)` and `alignedSlice(unitSize)` throw `UnsupportedOperationException` when `unitSize > 1`.

`alignedSlice` may throw `UnsupportedOperationException` if the platform cannot guarantee a stable aligned slice for that buffer type. If a direct buffer position is misaligned, access modes other than `get`/`set` throw `IllegalStateException`; any remaining atomicity guarantees of plain access are limited to the largest power of 2 dividing `gcd(underlying address, type size)`. Do not treat a misaligned `int` or `long` read/write as an atomic operation over the entire value.

Access mode rules for `byteBufferViewVarHandle` on a direct buffer:

- If the accessed address is misaligned, modes other than `get` and `set` throw `IllegalStateException`.
- If the address is aligned, read/write access modes are supported; `get` and `set` for `long`/`double` still carry no atomicity guarantee.
- Atomic update modes are guaranteed for `int`, `long`, `float`, `double`.
- Numeric atomic update and bitwise atomic update are guaranteed for `int` and `long`.

Therefore, do not check only `ByteBuffer.isDirect()`. Direct speaks only to where memory is stored; it does not prove every offset is aligned. Alignment must be verified at each accessed position and for the exact data type size.

## 4. `MemorySegment`: Alignment Applies to Both Heap and Native

The FFM API models a memory region with `MemorySegment`. There are two kinds:

- **Heap segment:** points to memory inside the Java heap, typically created with `MemorySegment.ofArray(...)`.
- **Native segment:** points to off-heap memory, typically allocated with `Arena.allocate(...)` or mapped from a file.

Both kinds of segments share the same read/write API and `VarHandle`. An important difference is that the alignment of a heap segment is determined by the backing array type; the alignment of a native segment is based on the physical address and the alignment specified at allocation.

With `MemorySegment`, atomic access via `VarHandle` is permitted only at aligned addresses. This rule applies to both heap segments and native segments. A `ValueLayout` specifies the size, byte order, and alignment of a value.

| Layout | Size | Default Alignment | Consequence for Atomic Update |
| --- | ---: | ---: | --- |
| `ValueLayout.JAVA_BYTE` | 1 byte | 1 byte | No integer atomic update for byte via memory layout VarHandle |
| `ValueLayout.JAVA_INT` | 4 bytes | 4 bytes | Supports `int` atomic update if the accessed address is aligned |
| `ValueLayout.JAVA_LONG` | 8 bytes | 8 bytes | Supports `long` atomic update if the accessed address is aligned |
| `ValueLayout.JAVA_INT_UNALIGNED` | 4 bytes | 1 byte | Only plain `get` and `set`; atomic modes are not supported |
| `ValueLayout.JAVA_LONG_UNALIGNED` | 8 bytes | 1 byte | Only plain `get` and `set`; atomic modes are not supported |

A VarHandle is considered aligned when the layout's alignment constraint `A` is greater than or equal to the access size `S` (`A >= S`). For unaligned layouts (`A < S`), only `get` and `set` are supported; other access modes throw `UnsupportedOperationException`. Even plain `get`/`set` on an unaligned layout can encounter word tearing.

## 5. Heap `MemorySegment`: Backing Array Type Determines Maximum Alignment

Do not equate a heap `ByteBuffer` with a heap `MemorySegment`. A heap `ByteBuffer` view VarHandle is always unaligned and offers only plain `get`/`set`. An FFM heap segment can support atomic access if the backing array provides sufficiently large alignment.

The JVM guarantees that array elements are aligned to their element size. Therefore, the maximum alignment of a heap segment is determined by the array type:

| Backing Array | Maximum Alignment |
| --- | ---: |
| `byte[]`, `boolean[]` | 1 byte |
| `short[]`, `char[]` | 2 bytes |
| `int[]`, `float[]` | 4 bytes |
| `long[]`, `double[]` | 8 bytes |

For example, `MemorySegment.ofArray(new byte[16])` has a maximum alignment of only 1 byte. Accessing this segment with `ValueLayout.JAVA_INT` (alignment 4) will fail. You can use `ValueLayout.JAVA_INT_UNALIGNED` to read/write binary data at any offset, but a VarHandle created from an unaligned layout does not support atomic updates.

If atomic `int` is needed, use a heap segment backed by `int[]`:

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

int[] counters = new int[4];
MemorySegment heapInts = MemorySegment.ofArray(counters);
VarHandle intHandle = ValueLayout.JAVA_INT.varHandle();

boolean updated = intHandle.compareAndSet(heapInts, 0L, 0, 1);
int previous = (int) intHandle.getAndAdd(heapInts, 0L, 1);

System.out.println("Updated: " + updated);
System.out.println("Previous value: " + previous);
System.out.println("Current value: " + counters[0]);
```

`ValueLayout.JAVA_INT.varHandle()` has variable type `int` and two coordinates `(MemorySegment, long)`. The offset is a byte offset; for `int[]`, offsets `0`, `4`, `8`, `12` correspond to consecutive elements and are all 4-byte aligned. A heap segment can be accessed from multiple threads; `compareAndSet`/`getAndAdd` operations are atomic at aligned positions.

To check whether a segment supports a layout's alignment, use `maxByteAlignment()`:

```java
boolean layoutSupported =
        heapInts.maxByteAlignment() >= ValueLayout.JAVA_INT.byteAlignment();
```

This check confirms the segment's maximum alignment satisfies the layout. The specific offset must still be aligned per the layout; for instance, an offset for `int` must be a multiple of 4.

### Case of a Byte Array Needing to Read an Unaligned Integer

```java
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

MemorySegment rawBytes = MemorySegment.ofArray(new byte[16]);
VarHandle unalignedInt = ValueLayout.JAVA_INT_UNALIGNED.varHandle();

unalignedInt.set(rawBytes, 1L, 0x12345678);
int decoded = (int) unalignedInt.get(rawBytes, 1L);

try {
    unalignedInt.compareAndSet(rawBytes, 1L, 0x12345678, 0);
} catch (UnsupportedOperationException ex) {
    System.out.println("Unaligned layout does not support compareAndSet");
}
```

This is the proper way to decode binary formats with fields located at unaligned offsets. If data must be shared and updated atomically, redesign the storage layout or copy the value to an aligned memory region before updating.

## 6. Native `MemorySegment`: Allocating with Explicit Alignment

For a native segment, `Arena.allocate(byteSize, byteAlignment)` allocates a memory region whose starting address satisfies the requested alignment. If storing `int` values, you can request alignment 4; if storing `long`, request alignment 8.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

public class NativeAtomicCounter {
    public static void main(String[] args) {
        VarHandle intHandle = ValueLayout.JAVA_INT.varHandle();

        try (Arena arena = Arena.ofShared()) {
            MemorySegment counter = arena.allocate(
                    Integer.BYTES, Integer.BYTES);

            intHandle.setVolatile(counter, 0L, 0);
            boolean changed = intHandle.compareAndSet(
                    counter, 0L, 0, 1);
            int oldValue = (int) intHandle.getAndAdd(
                    counter, 0L, 1);

            System.out.println("CAS success: " + changed);
            System.out.println("Old value: " + oldValue);
            System.out.println("New value: " + intHandle.getVolatile(counter, 0L));
        }
    }
}
```

`Arena.ofShared()` creates an arena allowing the segment to be accessed from multiple threads. `Arena.ofConfined()` allows only the thread owning the arena to access the segment; using a confined arena in a multithreaded example fails thread-confinement checks even if the VarHandle supports atomic modes. The arena's scope must also remain alive throughout access. When the arena closes, the segment becomes invalid.

For a native segment, the actual address at an offset is calculated from the base address plus the byte offset. If the layout requires 8 bytes, the resulting address must be divisible by 8. `Arena.allocate(size, alignment)` guarantees the base address; developers must still select appropriate offsets, such as `0`, `8`, `16` for consecutive `long` elements.

## 7. Supported Atomic Mode Categories

Not every data type and every access mode is available for every VarHandle. For an aligned memory layout VarHandle in Java SE 27, guaranteed groups are:

| Access Mode Group | Guaranteed Types |
| --- | --- |
| Read/write access modes | All layout carrier types; specifically plain `get`/`set` for `long`, `double`, `MemorySegment` have no atomicity guarantee |
| Atomic update | `int`, `long`, `float`, `double`, `MemorySegment` |
| Numeric atomic update | `int`, `long`, `MemorySegment` |
| Bitwise atomic update | `int`, `long`, `MemorySegment` |

For `float` and `double`, atomic update modes compare values by bit representation (`Float.floatToRawIntBits`, `Double.doubleToRawLongBits`). Hence, NaN representations with different payloads are not necessarily treated as the same value during atomic comparisons.

For `byteBufferViewVarHandle` on an aligned direct buffer, support differs: atomic updates are guaranteed for `int`, `long`, `float`, `double`, whereas numeric and bitwise atomic updates are guaranteed only for `int`, `long`. Always consult the documentation of the exact factory method rather than inferring support solely from the carrier type.

## 8. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `IllegalStateException` when calling `compareAndSet` on heap `ByteBuffer` | Heap ByteBuffer view VarHandle is always unaligned | Use an aligned `MemorySegment` or aligned direct ByteBuffer |
| `IllegalStateException` during atomic on direct `ByteBuffer` | Byte index is not aligned to type size | Check `alignmentOffset`; consider `alignedSlice` |
| `UnsupportedOperationException` on `byteArrayViewVarHandle` | Factory supports only plain `get`/`set` | Choose a memory region with a supported atomic mechanism |
| `UnsupportedOperationException` on FFM VarHandle | Unaligned layout (`A < S`) does not support atomic modes | Use an aligned layout and aligned address/offset |
| `IllegalArgumentException` when reading `int` from `byte[]` heap segment with `JAVA_INT` | Alignment 4 exceeds backing array's maximum alignment 1 | Use `int[]`/`long[]` segment or `JAVA_INT_UNALIGNED` for plain access |
| `WrongThreadException` | Native segment allocated by confined arena accessed from another thread | Use `Arena.ofShared()` when sharing is needed or pass access properly |
| `IllegalStateException` after closing arena | Segment lifetime has ended | Keep the arena alive until all operations finish |
| `IndexOutOfBoundsException` | Byte offset exceeds segment/buffer bounds | Check offset, byte size, and limit before accessing |

An atomic operation solves only the indivisibility of a single access at a single location. It does not automatically turn updates to multiple fields into a transaction, protect complex data structures on its own, or replace `MemorySegment` lifetime management rules.

## 9. Mechanism Selection Workflow

1. **Reading/writing binary formats only, not shared across threads:** heap `ByteBuffer` or `MemorySegment` with an appropriate layout suffices; pick byte order per the data format.
2. **Needing atomic updates on `ByteBuffer`:** use a direct buffer, verify alignment at the byte index, and only then use `byteBufferViewVarHandle` with atomic modes.
3. **Needing atomic updates on heap:** use VarHandle for ordinary fields/arrays or an FFM heap segment backed by an array type with suitable alignment like `int[]`/`long[]`. Do not use a heap ByteBuffer view VarHandle for this goal.
4. **Needing atomic updates on native memory:** allocate via `Arena` with explicit alignment, use aligned `ValueLayout` and VarHandle; choose `Arena.ofShared()` if multiple threads need access.
5. **Data has unaligned offsets:** use unaligned layouts for plain read/write or decode byte by byte; do not attempt to call atomic modes on unaligned layouts.
6. **Needing data synchronization across threads:** explicitly choose `getVolatile`/`setVolatile`, acquire/release, or atomic updates; do not rely on plain `get`/`set`.

If only updating counters on the Java heap, `AtomicInteger`, `AtomicLong`, or `VarHandle` on ordinary Java fields/arrays can be simpler than FFM. FFM is especially helpful when data has a binary layout, resides in native memory, or requires sharing a memory region described by `MemoryLayout`.

## 10. API Status and References

| Component | Current Status |
| --- | --- |
| `VarHandle` | Standard API since Java 9 |
| `ByteBuffer.alignmentOffset` / `alignedSlice` | Standard API since Java 9 |
| Foreign Function & Memory API (`MemorySegment`, `Arena`, `MemoryLayout`, `ValueLayout`) | Official since Java 22 under JEP 454 |
| Atomic access via FFM `VarHandle` | Standard API, subject to alignment and access mode restrictions |

Incubator/preview APIs or `sun.misc.Unsafe` are not needed for these examples. On JDK 23 and modern JDKs, prefer standard `VarHandle`, `ByteBuffer`, and the FFM API. FFM native access restrictions relate only to certain native function linking/calling operations; allocating and accessing memory segments as in the examples above does not require enabling preview.

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API finalized in JDK 22.
- [MethodHandles.byteBufferViewVarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — access mode restrictions of heap and direct ByteBuffers.
- [MethodHandles.byteArrayViewVarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — view VarHandle over byte arrays and supported modes.
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, memory ordering, and atomic updates.
- [ByteBuffer — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html) — `alignmentOffset`, `alignedSlice`, direct/non-direct buffers.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — heap/native segments, maximum alignment, bounds, and lifetime.
- [MemoryLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — VarHandle access mode restrictions by alignment and size.
- [ValueLayout — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — `JAVA_INT`, `JAVA_LONG`, unaligned layouts, and `varHandle()`.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — allocating native memory, alignment, and shared/confined lifetimes.
- [JLS §17.7: Non-Atomic Treatment of double and long](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.7) — atomicity limits of plain `long`/`double` access.

When evaluating an atomic operation on a memory region, simultaneously verify the backing memory kind, layout alignment, address/offset alignment, access mode, and lifetime/thread accessibility. An off-heap region is not automatically atomic; an on-heap region is not inherently barred from atomicity if its API and alignment allow it.
