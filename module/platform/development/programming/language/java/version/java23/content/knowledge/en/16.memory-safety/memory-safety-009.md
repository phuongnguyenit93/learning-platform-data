# `ValueLayout`, Data Size, and Alignment

## Objectives

After this article, you will be able to:

- Explain how `ValueLayout` describes a value in memory by size, alignment, byte order, and corresponding Java type.
- Read `byteSize()` and `byteAlignment()` to determine data size and alignment requirements.
- Choose appropriate layouts for primitive types, addresses, and unaligned data.
- Combine `ValueLayout` with `MemoryLayout`, `StructLayout`, `SequenceLayout`, and padding to describe data structures.
- Read and write data through `MemorySegment` according to declared layouts.
- Avoid confusing Java layouts with platform ABI-dependent C data types.

## API Status in Modern Java

`ValueLayout` belongs to the Foreign Function & Memory API (FFM API), in the `java.lang.foreign` package. This API provides a way to describe off-heap memory regions or on-heap memory represented by `MemorySegment`, read and write data within those regions, and link with native functions when needed.

The FFM API went through two incubator rounds in JDK 17–18 and three preview rounds in JDK 19–21. JEP 454 finalized the API in JDK 22. Thus, `ValueLayout`, `MemoryLayout`, `MemorySegment`, and `Arena` have been stable APIs since JDK 22; JDK 23 and current JDKs use this API without `--enable-preview` or `--add-modules`.

| Version | JEP | FFM API Status |
|---|---|---|
| JDK 17–18 | JEP 412, JEP 419 | Incubator. |
| JDK 19–21 | JEP 424, JEP 434, JEP 442 | Preview. |
| JDK 22 onward | JEP 454 | Stable in `java.base`. |

Examples in this article use the stable API of Java SE 27. Do not use packages or calls belonging to old incubator/preview releases.

## What Does `ValueLayout` Describe?

`ValueLayout` describes a basic value residing in memory. Each layout has four important characteristics:

- **Size (`byteSize`)**: number of bytes the value occupies in memory.
- **Alignment (`byteAlignment`)**: constraint on the starting address of the value.
- **Byte order (`order`)**: how bytes of a multi-byte value are ordered, such as big-endian or little-endian.
- **Carrier type (`carrier`)**: the Java type used when reading or writing the value, such as `int.class`, `long.class`, or `double.class`.

`ValueLayout` is a kind of `MemoryLayout`. A layout only describes how to interpret a memory region; it neither allocates memory itself nor acts as a Java object holding a value. Allocation is normally performed by `Arena`, while `MemorySegment` represents the allocated memory region.

```mermaid
flowchart TD
    A[ValueLayout] --> B[byteSize: byte count]
    A --> C[byteAlignment: alignment]
    A --> D[order: byte order]
    A --> E[carrier: Java type]
    F[MemorySegment] --> G[Read / write per layout]
    A --> G
```

## Size and Alignment of Built-In Layouts

`ValueLayout` provides constants for Java primitive types and addresses. The `JAVA_*` layouts use the native byte order of the host machine.

| Layout | Java Carrier | Size | Default Alignment |
|---|---|---:|---:|
| `JAVA_BOOLEAN` | `boolean` | 1 byte | 1 byte |
| `JAVA_BYTE` | `byte` | 1 byte | 1 byte |
| `JAVA_CHAR` | `char` | 2 bytes | 2 bytes |
| `JAVA_SHORT` | `short` | 2 bytes | 2 bytes |
| `JAVA_INT` | `int` | 4 bytes | 4 bytes |
| `JAVA_FLOAT` | `float` | 4 bytes | 4 bytes |
| `JAVA_LONG` | `long` | 8 bytes | 8 bytes |
| `JAVA_DOUBLE` | `double` | 8 bytes | 8 bytes |
| `ADDRESS` | `MemorySegment` | Pointer size | Pointer size |

`ADDRESS` is platform-dependent: typically 8 bytes on 64-bit environments and 4 bytes on 32-bit environments. Do not assume all addresses have a fixed size of 8 bytes.

You can inspect these characteristics directly from the layout:

```java
import java.lang.foreign.ValueLayout;

System.out.println(ValueLayout.JAVA_INT.byteSize());
System.out.println(ValueLayout.JAVA_INT.byteAlignment());
System.out.println(ValueLayout.JAVA_INT.carrier());
System.out.println(ValueLayout.JAVA_INT.order());
```

Typical output for `JAVA_INT` is size 4 bytes, alignment 4 bytes, carrier `int`, and the machine's native byte order.

**Size and alignment are two different concepts.** A value may occupy 4 bytes yet require its starting address to be divisible by 4. Alignment does not make the value occupy extra bytes itself; it governs valid positions of the value in memory.

## Understanding Alignment Requirements

If a layout has `byteAlignment() = 4`, the starting address of the data region must be divisible by 4. With alignment 8, the starting address must be divisible by 8. This rule applies to the effective address of the access, meaning the segment address plus the offset used for reading or writing.

For example, an `int` located at offset 4 in an appropriately aligned segment can be accessed with `JAVA_INT`. If the same segment accesses an `int` at offset 1, the address no longer satisfies 4-byte alignment and the operation may throw `IllegalArgumentException`.

```text
Offset:  0   1   2   3   4   5   6   7
         +---+---+---+---+---+---+---+---+
Bytes:   | b |   padding   |       int   |
         +---+---+---+---+---+---+---+---+
                         ^
                         offset 4: 4-byte alignment
```

When allocating via `arena.allocate(layout)`, the allocator uses the layout's size and alignment. When accessing an existing segment, FFM checks bounds, lifecycle, per-thread access permissions, and the layout's alignment requirements.

## Customizing Layouts: Byte Order, Alignment, and Field Names

Built-in layouts are immutable. Methods like `withOrder`, `withByteAlignment`, and `withName` return a new layout with adjusted characteristics; they do not modify the original constants.

### Changing Byte Order

Byte order affects how multi-byte values are interpreted. For instance, the value `0x01020304` is stored as different byte sequences depending on order:

| Byte Order | Byte Sequence |
|---|---|
| Big-endian | `01 02 03 04` |
| Little-endian | `04 03 02 01` |

You can create a layout with an explicit byte order:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

ValueLayout.OfInt networkInt =
    ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

ValueLayout.OfInt nativeInt =
    ValueLayout.JAVA_INT.withOrder(ByteOrder.nativeOrder());
```

Use the byte order mandated by the file format or network protocol. `ByteOrder.nativeOrder()` is appropriate when data is defined in the byte order of the current machine, such as many in-process native structures.

### Changing Alignment

`withByteAlignment(long)` changes the alignment constraint and accepts only powers of 2. For example:

```java
ValueLayout.OfInt packedInt = ValueLayout.JAVA_INT.withByteAlignment(1);
```

This layout still has size 4 bytes and carrier `int`, but permits weaker alignment. Use this only when the data format or ABI genuinely requires it. Lowering alignment to work around a layout error does not mean that structure is compatible with the native ABI.

### Naming a Layout

`withName("fieldName")` attaches a name to a layout so fields can be accessed using `MemoryLayout.PathElement.groupElement(...)`. Field names are helpful when describing structs with multiple members.

## Unaligned Layouts

FFM provides constants such as `JAVA_CHAR_UNALIGNED`, `JAVA_SHORT_UNALIGNED`, `JAVA_INT_UNALIGNED`, `JAVA_LONG_UNALIGNED`, `JAVA_FLOAT_UNALIGNED`, `JAVA_DOUBLE_UNALIGNED`, and `ADDRESS_UNALIGNED`. They have the same respective sizes and carriers but use 1-byte alignment, suited for data regions without guaranteed natural alignment.

Example reading a 32-bit integer starting at offset 1:

```java
int value = segment.get(ValueLayout.JAVA_INT_UNALIGNED, 1);
```

This is an appropriate choice when reading byte-packed structures or binary formats whose fields start at arbitrary offsets. If data follows an ABI requiring natural alignment, use the default aligned layouts. Unaligned access can be less efficient depending on CPU architecture and does not substitute for accurately describing the ABI.

## Combining `ValueLayout` into Data Structures

`MemoryLayout` allows basic layouts to be combined into complex structures:

- `structLayout(...)`: fields placed sequentially one after another.
- `unionLayout(...)`: fields sharing memory starting at the same offset; size is the size of the largest member.
- `sequenceLayout(count, elementLayout)`: repeating the same layout multiple times.
- `paddingLayout(byteSize)`: describing padding regions that hold no application values.

### Example: Struct with Explicit Padding

Suppose a native structure has the form:

```c
struct Header {
    unsigned char kind;
    int count;
    double ratio;
};
```

With natural alignment of fields, `kind` occupies byte 0. The `count` field needs to start at an offset divisible by 4, so there are 3 bytes of padding after `kind`. `ratio` starts at offset 8 to satisfy 8-byte alignment. `JAVA_BYTE` has a signed Java `byte` carrier; if reading a C `unsigned char` value and an unsigned integer is needed, use `Byte.toUnsignedInt(kind)` to interpret the 0–255 range properly.

Describing the structure with FFM:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

static final StructLayout HEADER = MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE.withName("kind"),
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT.withName("count"),
    ValueLayout.JAVA_DOUBLE.withName("ratio")
).withName("Header");
```

Characteristics of this layout:

| Member | Offset | Size | Alignment |
|---|---:|---:|---:|
| `kind` | 0 | 1 byte | 1 byte |
| Padding | 1 | 3 bytes | 1 byte |
| `count` | 4 | 4 bytes | 4 bytes |
| `ratio` | 8 | 8 bytes | 8 bytes |
| **Total struct** | **0** | **16 bytes** | **8 bytes** |

`HEADER.byteSize()` returns 16 and `HEADER.byteAlignment()` returns 8. Field offsets can be retrieved by name:

```java
long countOffset = HEADER.byteOffset(
    MemoryLayout.PathElement.groupElement("count")
);

long ratioOffset = HEADER.byteOffset(
    MemoryLayout.PathElement.groupElement("ratio")
);
```

### `structLayout` Does Not Insert Padding Automatically

This is a common pitfall when describing native structures. `MemoryLayout.structLayout(...)` places members sequentially in the order passed and **does not automatically insert padding for alignment**.

The following example is invalid because `JAVA_INT` starts at offset 1, which is not divisible by 4-byte alignment:

```java
MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE,
    ValueLayout.JAVA_INT
);
```

To describe a naturally aligned struct, explicit padding must be added:

```java
MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE,
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT
);
```

Another way is lowering the member's alignment with `withByteAlignment`, creating a packed layout. Do that only when the native definition actually uses a packed struct; do not use it as a quick fix for alignment errors.

### Array of Structs

`sequenceLayout` describes a sequence of elements sharing the same layout:

```java
MemoryLayout headers = MemoryLayout.sequenceLayout(100, HEADER);
```

The size of a sequence equals the element count multiplied by the size of one element. In the example above, 100 elements occupy 1,600 bytes. The element size must be compatible with its alignment so subsequent elements still start at valid positions; `sequenceLayout` verifies this condition.

## Reading and Writing Values by Layout

`MemorySegment.get(layout, offset)` and `set(layout, offset, value)` read or write data at an offset in bytes. The layout dictates the carrier, size, byte order, and alignment of the operation.

Complete example using `Arena` to allocate a memory region matching the `HEADER` struct:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

public class ValueLayoutDemo {
    static final StructLayout HEADER = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("count"),
        ValueLayout.JAVA_DOUBLE.withName("ratio")
    ).withName("Header");

    static final long KIND_OFFSET = HEADER.byteOffset(
        MemoryLayout.PathElement.groupElement("kind")
    );
    static final long COUNT_OFFSET = HEADER.byteOffset(
        MemoryLayout.PathElement.groupElement("count")
    );
    static final long RATIO_OFFSET = HEADER.byteOffset(
        MemoryLayout.PathElement.groupElement("ratio")
    );

    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(HEADER);

            segment.set(ValueLayout.JAVA_BYTE, KIND_OFFSET, (byte) 1);
            segment.set(ValueLayout.JAVA_INT, COUNT_OFFSET, 42);
            segment.set(ValueLayout.JAVA_DOUBLE, RATIO_OFFSET, 0.75);

            byte kind = segment.get(ValueLayout.JAVA_BYTE, KIND_OFFSET);
            int count = segment.get(ValueLayout.JAVA_INT, COUNT_OFFSET);
            double ratio = segment.get(ValueLayout.JAVA_DOUBLE, RATIO_OFFSET);

            System.out.println("size=" + HEADER.byteSize());
            System.out.println("alignment=" + HEADER.byteAlignment());
            System.out.println("kind=" + kind + ", count=" + count + ", ratio=" + ratio);
        }
    }
}
```

`arena.allocate(HEADER)` allocates the full 16 bytes aligned according to the layout's requirement. `Arena.ofConfined()` confines the segment to the thread that created the arena and automatically frees the memory upon exiting try-with-resources. Do not use `segment` after the arena has closed.

The `get`/`set` operations also check that the segment is still alive, the thread has access permission, the offset is within bounds, and the address satisfies alignment. These checks help prevent many memory-access bugs common in native code.

## Mapping C Types: Do Not Assume `long` Is Always 8 Bytes

`ValueLayout.JAVA_LONG` describes the Java `long` type, which has an 8-byte size. This does not mean it corresponds to every C numeric type with a similar name. `char` in C is also not equivalent to Java `char`: Java `char` is a 2-byte UTF-16 code unit, whereas C `char` is typically 1 byte. The C `long` type has a size that depends on the ABI's data model. For example:

- On Linux/x64 under the LP64 model, C `long` is typically 8 bytes.
- On Windows/x64 under the LLP64 model, C `long` is typically 4 bytes.

Therefore, do not mechanically use `JAVA_LONG` to describe every C `long` field. When working with a native linker, obtain standard layouts according to the current ABI:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.util.Map;

Map<String, MemoryLayout> cLayouts =
    Linker.nativeLinker().canonicalLayouts();

MemoryLayout cLong = cLayouts.get("long");
MemoryLayout cSizeT = cLayouts.get("size_t");
MemoryLayout cPointer = cLayouts.get("void*");
```

These layouts are provided by the native linker based on the operating system, CPU architecture, and ABI. C types such as `bool`, `char`, `short`, `int`, `long`, `long long`, `float`, `double`, `size_t`, `wchar_t`, and `void*` can have layouts different from the corresponding Java constants. When handling C `bool`, `char`, or `wchar_t` fields, use the linker's canonical layouts instead of inferring from `JAVA_BOOLEAN`, `JAVA_BYTE`, or `JAVA_CHAR`.

`ValueLayout.ADDRESS` describes an address of the platform's pointer size. This is an address layout, not a `long` integer layout; use `AddressLayout` when describing pointers in native structures.

## Common Mistakes

- **Confusing `byteSize` with `byteAlignment`:** size is the number of bytes occupied; alignment is the condition on the starting address.
- **Assuming structs self-align:** `structLayout` does not insert padding automatically. Padding bytes must be described explicitly.
- **Using naturally aligned layouts for packed data:** if a binary format does not guarantee alignment, use the appropriate unaligned layout.
- **Lowering alignment to avoid errors:** lower alignment only when the ABI or data format requires a packed layout.
- **Assuming byte order is always the same:** `JAVA_*` constants use native byte order; files and protocols may mandate specific big-endian or little-endian ordering.
- **Using `JAVA_LONG` for C `long`:** the size of C `long` differs between LP64 and LLP64. Obtain the layout from `Linker.canonicalLayouts()`.
- **Treating `ADDRESS` as a 64-bit integer:** pointer size is platform-dependent; use `AddressLayout`.
- **Ignoring `Arena` lifecycles:** segments are no longer valid after the arena closes. Keep segments within the proper usage scope.
- **Ignoring bounds and thread access:** every offset must lie within the segment and the thread must be permitted to access the segment.

## Conclusion

`ValueLayout` describes a value in memory by size, alignment, byte order, and carrier type. `MemoryLayout` combines values into structs, unions, or sequences; padding must be explicitly described because `structLayout` does not automatically align members. When reading and writing, `MemorySegment` uses the layout to check size, alignment, and access bounds. The FFM API has been stable since JDK 22, so it can be used directly on JDK 23 and later without enabling preview. When mapping native data, use layouts matching the platform ABI, especially for `long`, `size_t`, and pointers.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — finalizes FFM API in JDK 22.
- [Java SE 27 API — `ValueLayout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html) — built-in layouts, carrier, byte order, size, and alignment.
- [Java SE 27 API — `MemoryLayout`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html) — `byteSize`, `byteAlignment`, struct, sequence, union, padding, and layout paths.
- [Java SE 27 API — `MemorySegment`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — reading/writing by layout and bounds, alignment, lifetime, and thread access checks.
- [Java SE 27 API — `Arena`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — allocating native memory with specific size and alignment, managing segment lifecycles.
- [Java SE 27 API — `Linker.canonicalLayouts()`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html#canonicalLayouts()) — mapping C data types per platform ABI.
- [Oracle Java 22 — Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/22/core/foreign-function-and-memory-api.html) — overview of FFM API after finalization.
