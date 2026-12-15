# Reading and Writing Data with ValueLayout: Data Types, Byte Order, and Alignment

The Foreign Function & Memory API (FFM), official since Java 22, provides a way to read and write data in a memory region via `MemorySegment` and `ValueLayout`. `MemorySegment` represents the memory region; `ValueLayout` describes how to interpret part of that region as a Java value such as `int`, `long`, `float`, or an address.

When reading or writing binary data, you must specify the correct data type, byte order, and alignment requirement of each field. This information must match the actual data format, such as a C struct, a binary file, or a network protocol. This article uses the `java.lang.foreign` API standardized in Java 22 and still applicable in modern JDKs.

## 1. Roles of MemorySegment and ValueLayout

`MemorySegment` provides a contiguous memory region of a defined size. That region may reside in the Java heap, off-heap (native memory), or be mapped from a file. Read and write operations on a segment are bounded within the memory range the segment represents.

`ValueLayout` describes how to interpret bytes in memory as a value. Every value layout contains four main characteristics:

- **Java type accepted/returned (carrier):** e.g., `int`, `long`, `float`, `double`, or `MemorySegment` for addresses.
- **Size (`byteSize`):** number of bytes to read or write.
- **Alignment (`byteAlignment`):** address alignment requirement when accessing.
- **Byte order (`order`):** how bytes of a multi-byte value are ordered.

For example, `ValueLayout.JAVA_INT` describes a Java `int` value with a size of 4 bytes, 4-byte alignment, and the native byte order of the host machine.

## 2. Built-in ValueLayouts

FFM provides layouts for Java primitive types and addresses:

| ValueLayout | Java type (carrier) | Size |
| --- | --- | ---: |
| `JAVA_BOOLEAN` | `boolean` | 1 byte |
| `JAVA_BYTE` | `byte` | 1 byte |
| `JAVA_CHAR` | `char` | 2 bytes |
| `JAVA_SHORT` | `short` | 2 bytes |
| `JAVA_INT` | `int` | 4 bytes |
| `JAVA_LONG` | `long` | 8 bytes |
| `JAVA_FLOAT` | `float` | 4 bytes |
| `JAVA_DOUBLE` | `double` | 8 bytes |
| `ADDRESS` | `MemorySegment` | Depends on machine address size |

These layouts can be inspected using `byteSize()`, `byteAlignment()`, `order()`, and `carrier()`:

```java
import java.lang.foreign.ValueLayout;

System.out.println(ValueLayout.JAVA_INT.byteSize());      // 4
System.out.println(ValueLayout.JAVA_INT.byteAlignment()); // 4
System.out.println(ValueLayout.JAVA_INT.carrier());       // int
System.out.println(ValueLayout.JAVA_INT.order());         // Native byte order
```

The sizes of Java layouts reflect their corresponding Java types. In particular, the alignment of `JAVA_LONG` and `JAVA_DOUBLE` can be platform-dependent; on 64-bit systems it is typically 8 bytes, whereas on some 32-bit systems it is 4 bytes.

## 3. Reading and Writing a Value at an Offset

The `MemorySegment.get(...)` and `MemorySegment.set(...)` methods read or write a value according to the supplied layout. The offset is measured in bytes and starts at 0 at the beginning of the segment.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ReadWriteValue {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(8, 4);

            // Write two int values, each occupying 4 bytes.
            segment.set(ValueLayout.JAVA_INT, 0, 120);
            segment.set(ValueLayout.JAVA_INT, 4, 350);

            // Read back from the exact offsets written.
            int first = segment.get(ValueLayout.JAVA_INT, 0);
            int second = segment.get(ValueLayout.JAVA_INT, 4);

            System.out.println(first);  // 120
            System.out.println(second); // 350
        }
    }
}
```

In this example, the segment has 8 bytes and is allocated with 4-byte alignment. The first `int` field starts at offset 0, and the second starts at offset 4. You must use the same type, byte order, and offset conventions when reading the data back.

Read and write operations perform bounds checks. If the offset is negative or the accessed range exceeds `segment.byteSize()`, the operation fails with `IndexOutOfBoundsException`. If the segment's lifetime has ended or the current thread is not permitted to access the segment, FFM also detects and reports the error.

## 4. Distinguishing Byte Offset from Element Index

`get` and `set` accept a byte offset. When working with a sequence of elements of the same type, `getAtIndex` and `setAtIndex` are more convenient because they take a logical index; FFM automatically multiplies the index by the layout's size.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class IntArraySegment {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            long count = 3;
            long size = count * ValueLayout.JAVA_INT.byteSize();
            MemorySegment numbers = arena.allocate(
                    size,
                    ValueLayout.JAVA_INT.byteAlignment()
            );

            numbers.setAtIndex(ValueLayout.JAVA_INT, 0, 10);
            numbers.setAtIndex(ValueLayout.JAVA_INT, 1, 20);
            numbers.setAtIndex(ValueLayout.JAVA_INT, 2, 30);

            for (long i = 0; i < count; i++) {
                System.out.println(numbers.getAtIndex(ValueLayout.JAVA_INT, i));
            }
        }
    }
}
```

With `JAVA_INT`, index 0 corresponds to offset 0, index 1 to offset 4, and index 2 to offset 8. `getAtIndex` does not take a byte offset. If you need to access a field at a specific byte position within a structure, use `get` or `set` with an explicit offset.

## 5. Byte Order: Big-Endian and Little-Endian

Byte order determines the ordering of bytes in a multi-byte value:

- **Big-endian:** the most significant byte is stored at the lowest address.
- **Little-endian:** the least significant byte is stored at the lowest address.

For the hexadecimal value `0x01020304`, the 4-byte representations are:

| Offset | Big-endian | Little-endian |
| ---: | ---: | ---: |
| 0 | `01` | `04` |
| 1 | `02` | `03` |
| 2 | `03` | `02` |
| 3 | `04` | `01` |

The `JAVA_*` layouts default to `ByteOrder.nativeOrder()`, which is the byte order of the running machine. If data comes from a file or protocol that specifies a particular byte order, create a new layout using `withOrder(...)` rather than relying on the default.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public class ByteOrderDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(4, 4);

            ValueLayout.OfInt bigEndianInt =
                    ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

            segment.set(bigEndianInt, 0, 0x01020304);

            int value = segment.get(bigEndianInt, 0);
            byte firstByte = segment.get(ValueLayout.JAVA_BYTE, 0);

            System.out.printf("Value: 0x%08X%n", value);
            System.out.printf("First byte: 0x%02X%n",
                    Byte.toUnsignedInt(firstByte));
        }
    }
}
```

Output:

```text
Value: 0x01020304
First byte: 0x01
```

`withOrder` returns a new layout with the same type, size, and alignment, but using the specified byte order. It does not convert or modify data already sitting in the segment. When writing as Big-endian, you must read using the corresponding Big-endian layout to retrieve the same value.

`ByteOrder.BIG_ENDIAN` usually fits network or file formats that specify Big-endian; `ByteOrder.LITTLE_ENDIAN` fits formats specifying Little-endian. No single byte order is right for every data source: follow the data specification.

## 6. Data Alignment

Alignment is a requirement on the starting address of an access. A layout with `byteAlignment()` equal to 4 requires the target address to be divisible by 4. `ValueLayout.JAVA_INT` has 4-byte alignment, so offsets such as 0, 4, and 8 are valid when the segment's starting address is properly aligned; offset 1 is not valid for this layout.

When allocating native memory, you can request alignment for the segment's starting address:

```java
MemorySegment segment = arena.allocate(16, ValueLayout.JAVA_INT.byteAlignment());
```

Or allocate directly by layout so the allocator uses the layout's size and alignment:

```java
MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
```

When laying out multiple fields in a structure, you must account for padding between fields so each field begins at an appropriate offset. For instance, a 4-byte `int` placed at offset 0 may typically be followed by a `long` at offset 8 on an ABI with 8-byte alignment, with 4 bytes of padding between them. Actual C structs must be checked against the ABI and the linker's layouts; do not assume every compiler uses identical padding.

### Unaligned Data

Some binary formats pack fields consecutively without adding padding. In such cases, certain multi-byte values may begin at offsets not divisible by their natural alignment. You can describe this kind of access using an unaligned layout, such as `JAVA_INT_UNALIGNED`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

public class UnalignedAccess {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment packet = arena.allocate(5, 1);

            ValueLayout.OfInt packedInt =
                    ValueLayout.JAVA_INT_UNALIGNED
                            .withOrder(ByteOrder.LITTLE_ENDIAN);

            packet.set(packedInt, 1, 0x12345678);
            int value = packet.get(packedInt, 1);

            System.out.printf("0x%08X%n", value);
        }
    }
}
```

The `JAVA_INT_UNALIGNED` layout has 1-byte alignment so it can be used at offset 1. The data still occupies 4 bytes; only the alignment constraint changes. Unaligned accesses can affect performance or compatibility on some platforms, so use them only when the data format genuinely requires them.

In addition to the `*_UNALIGNED` constants, you can create custom layouts using `withByteAlignment(1)`. The alignment value must be positive and a power of 2.

## 7. Using the Right ValueLayout for C Data Types

Do not equate every C type with a Java type that has a similar name. The size and alignment of C types depend on the ABI, compiler, operating system, and CPU architecture. For example, `long` in C is typically 8 bytes on Linux/x64 but 4 bytes on Windows/x64; `size_t` also varies between 32-bit and 64-bit models.

When working with C libraries via the native linker, obtain the ABI's canonical layouts using `Linker.canonicalLayouts()`:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;

public class CLayouts {
    public static void main(String[] args) {
        Linker linker = Linker.nativeLinker();
        MemoryLayout cLong = linker.canonicalLayouts().get("long");

        System.out.println("C long size: " + cLong.byteSize());
        System.out.println("C long alignment: " + cLong.byteAlignment());
    }
}
```

The native linker provides canonical layouts for common C types such as `bool`, `char`, `short`, `int`, `long`, `long long`, `float`, `double`, `size_t`, `wchar_t`, and `void*`. Specific layouts can differ between ABIs. C pointers are described using `ValueLayout.ADDRESS`; unsigned integer types typically use the layout corresponding to the signed type of the same size and require handling value ranges properly during conversion.

`ValueLayout.JAVA_LONG` always describes an 8-byte Java `long`, not C `long` across all platforms. When reading a C `long` field, use the corresponding ABI layout rather than picking a layout based on the name.

## 8. Combining Multiple Layouts for a Data Structure

When data has multiple fields, you can describe the structure using `MemoryLayout.structLayout(...)` and name each field. The following example describes a simple structure containing two Java integers:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

public class StructAccess {
    private static final MemoryLayout POINT_LAYOUT = MemoryLayout.structLayout(
            ValueLayout.JAVA_INT.withName("x"),
            ValueLayout.JAVA_INT.withName("y")
    );

    public static void main(String[] args) {
        var xHandle = POINT_LAYOUT.varHandle(groupElement("x"));
        var yHandle = POINT_LAYOUT.varHandle(groupElement("y"));

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment point = arena.allocate(POINT_LAYOUT);

            xHandle.set(point, 15);
            yHandle.set(point, 25);

            System.out.println("x = " + (int) xHandle.get(point));
            System.out.println("y = " + (int) yHandle.get(point));
        }
    }
}
```

The example uses `VarHandle` instances created from layout paths to access fields by name. When describing actual C structs, add padding layouts and correct alignment according to the ABI if the structure has gaps between fields. `structLayout` does not automatically deduce C layouts from headers; developers must accurately describe the native structure.

## 9. Common Errors and How to Avoid Them

| Issue | Cause | Solution |
| --- | --- | --- |
| Reading back an unexpected number | Using the wrong byte order or wrong layout type. | Verify the data format and select the appropriate `withOrder(...)`. |
| `IndexOutOfBoundsException` | Offset or access size exceeds segment bounds. | Check `byteSize()` and calculate offsets before reading or writing. |
| `IllegalArgumentException` on access | Target address does not satisfy the layout's alignment. | Choose an aligned offset or an unaligned layout if the format requires it. |
| Wrong C value on another OS | Using a Java layout instead of an ABI layout, such as assuming C `long` is always 8 bytes. | Use `Linker.canonicalLayouts()` and ABI documentation. |
| Accessing after arena closes | Memory lifetime has ended. | Keep the segment within the open arena's scope; use try-with-resources to close at the right time. |

Operations on `MemorySegment` check spatial bounds, lifetime, and thread access permissions. These checks help catch many access errors, but they cannot verify that the bytes being read actually carry the right business meaning or the exact structure expected by a native library.

## 10. When Should You Use ValueLayout?

`ValueLayout` is suitable when reading and writing primitive-typed fields in native memory, memory-mapped files, or binary data buffers. It is especially useful when working with C libraries, structured file formats, network protocols, or data shared between Java and native code.

Before reading or writing, determine four pieces of information: data type, size, byte order, and alignment. For data governed by a C ABI, obtain canonical layouts from the native linker; for file or protocol formats, follow the format specification. Always check offsets, segment bounds, and arena lifetimes to avoid misreading data or accessing invalid memory.

## 11. References

- [Java SE 22 — ValueLayout](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/ValueLayout.html) — data types, carrier, byte order, and alignment.
- [Java SE 22 — MemorySegment](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/MemorySegment.html) — read and write operations by layout and offset.
- [Java SE 22 — Arena](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Arena.html) — native memory allocation with size and alignment.
- [Java SE 22 — Linker](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/Linker.html) — canonical layouts for C data types by ABI.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — official API since Java 22.
