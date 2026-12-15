# MemoryLayout, ValueLayout, and Data Alignment in Java 27

When a Java application reads a binary file, exchanges data with a C library, or stores structures in memory **outside the Java heap** (*off-heap*), knowing only "12 bytes are needed" is not enough. You must also know **which bytes each field occupies, how wide it is, which byte order it uses, and whether the address satisfies alignment constraints**.

The stable **Foreign Function & Memory (FFM)** API in Java SE 27 provides these foundational abstractions:

- `MemoryLayout`: a **structural description** of memory — size, alignment, field names, and nested elements. It does not contain data itself.
- `ValueLayout`: a type of `MemoryLayout` describing how to read/write **a basic value**, such as `int`, `long`, `float`, `double`, `byte`, or an address.
- `MemorySegment`: the **actual memory region** being accessed; it has size, bounds, lifecycle, and thread-access policies.
- `Arena`: the mechanism for **allocating and managing the lifecycle** of native memory regions.

This lesson belongs to the **Off-Heap Memory and Native Code** chapter in the **Java 27 and Related Knowledge** module. The `java.lang.foreign` APIs used are current standard features; the memory-access examples in this lesson **do not require preview** and do not require calling native functions. When integrating with an actual C library, you must still verify the **ABI** of the operating system, CPU architecture, and compiler.

## 1. Distinguishing Layout, Segment, and Arena

Imagine a record with three fields:

```text
┌─────────┬───────────────┬───────────┐
│ type    │ value         │ flags     │
│ 1 byte  │ 4 bytes       │ 2 bytes   │
└─────────┴───────────────┴───────────┘
```

Simply adding 1 + 4 + 2 and concluding the record is 7 bytes long can be **incorrect**. If `value` requires an address divisible by 4, it cannot be placed directly at offset 1 in a naturally aligned layout. You may need **3 bytes of padding** before `value`, plus trailing padding at the end of the structure when storing it in an array.

The roles:

| Concept | Question It Answers | Example |
| --- | --- | --- |
| `MemoryLayout` | Which bytes belong to which field, and what are the size and alignment? | `structLayout(...)` |
| `ValueLayout` | How many bytes represent one value, which Java type, and which byte order? | `JAVA_INT.withOrder(BIG_ENDIAN)` |
| `MemorySegment` | Which actual memory region is being read/written and what are its valid bounds? | `segment.get(JAVA_INT, 4)` |
| `Arena` | Who allocates native memory and when is it freed? | `try (Arena arena = Arena.ofConfined())` |

A `MemoryLayout` can be **reused** to describe many segments or many elements of the same structure. Creating a layout does not allocate memory; allocating a segment does not automatically assign meaning to the bytes inside it.

### 1.1. Scope of the FFM API

`java.lang.foreign` has been standardized since Java 22 and continues to be available in Java 27. This API aims to access data and functions outside the Java runtime with safety checks for **size, lifetime, and thread confinement**.

You do not need `sun.misc.Unsafe`, manual address arithmetic, or unchecked memory access to learn how to describe layouts. For actual native interoperability, distinguish between **describing memory** (the examples here) and **calling C functions via Linker**, which carries separate native-access conditions.

## 2. Hierarchy of MemoryLayout Types

`MemoryLayout` is a sealed interface with these primary subtypes:

| Layout Type | Data Described | How to Create |
| --- | --- | --- |
| `ValueLayout` | A single basic value | `ValueLayout.JAVA_INT`, `JAVA_SHORT`... |
| `AddressLayout` | An address/pointer value | `ValueLayout.ADDRESS` |
| `PaddingLayout` | Bytes carrying no business value | `MemoryLayout.paddingLayout(3)` |
| `SequenceLayout` | N elements of the same layout | `MemoryLayout.sequenceLayout(10, element)` |
| `StructLayout` | Members placed **sequentially** | `MemoryLayout.structLayout(a, b, ...)` |
| `UnionLayout` | Members sharing the same **starting offset** | `MemoryLayout.unionLayout(a, b, ...)` |

`StructLayout` and `UnionLayout` are both variants of `GroupLayout`.

Example:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

MemoryLayout pair = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
);

System.out.println(pair.byteSize());      // 8
System.out.println(pair.byteAlignment()); // 4
```

Two `int` fields are 4 bytes each, starting at offsets 0 and 4. The structure has a total size of 8 bytes and a natural alignment of 4 bytes.

### 2.1. Layouts Are Immutable Values

Layouts are **immutable, thread-safe, value-based** objects. When you write:

```java
ValueLayout.OfInt bigEndian =
        ValueLayout.JAVA_INT.withOrder(java.nio.ByteOrder.BIG_ENDIAN);
```

Java creates a layout with the desired byte order; it **does not mutate** the `JAVA_INT` constant used elsewhere.

Do not use `==` to compare the contents of two layouts. If you need to compare descriptions, use `equals` per the API contract.

## 3. ValueLayout: Carrier Type, Size, and Byte Order

Every `ValueLayout` carries at least four pieces of information:

1. `carrier()` — the Java type used for reading/writing, such as `int.class` or `long.class`.
2. `byteSize()` — the number of bytes for one value.
3. `byteAlignment()` — the address alignment constraint in bytes.
4. `order()` — the byte order of a multi-byte value.

Common constants:

| Layout | Carrier | Size (bytes) | Standard Alignment (bytes) |
| --- | --- | ---: | ---: |
| `JAVA_BYTE` | `byte` | 1 | 1 |
| `JAVA_BOOLEAN` | `boolean` | 1 | 1 |
| `JAVA_SHORT` | `short` | 2 | 2 |
| `JAVA_CHAR` | `char` | 2 | 2 |
| `JAVA_INT` | `int` | 4 | 4 |
| `JAVA_FLOAT` | `float` | 4 | 4 |
| `JAVA_LONG` | `long` | 8 | 8 |
| `JAVA_DOUBLE` | `double` | 8 | 8 |
| `ADDRESS` | `MemorySegment` | Depends on platform address width | Platform-dependent |

For built-in Java layouts, the default byte order is `ByteOrder.nativeOrder()`. Do not assume every machine is little-endian or every file format uses native order.

```java
import java.lang.foreign.ValueLayout;

System.out.println(ValueLayout.JAVA_INT.carrier());       // int
System.out.println(ValueLayout.JAVA_INT.byteSize());      // 4
System.out.println(ValueLayout.JAVA_INT.byteAlignment()); // 4
```

### 3.1. _UNALIGNED Constants for Reading Packed Data

For multi-byte types, there are also `JAVA_SHORT_UNALIGNED`, `JAVA_INT_UNALIGNED`, `JAVA_LONG_UNALIGNED`, `JAVA_FLOAT_UNALIGNED`, `JAVA_DOUBLE_UNALIGNED`, and corresponding variants.

```java
System.out.println(ValueLayout.JAVA_INT_UNALIGNED.byteSize());      // 4
System.out.println(ValueLayout.JAVA_INT_UNALIGNED.byteAlignment()); // 1
```

This is still a **4-byte** `int`; it only lowers the address alignment constraint to 1 byte. Unaligned **does not mean** the data is automatically converted to another "compressed" type, nor does it alter byte order.

## 4. What Is Alignment?

**Alignment** is the requirement that the starting address of a value or structure be divisible by a specific number of bytes. If a value requires 4-byte alignment, addresses 0, 4, 8, 12... (relative to an aligned memory start) are suitable; offsets 1, 2, 3 are not.

```text
Offset:     0   1   2   3   4   5   6   7
            ├───┬───┬───┬───┬───┬───┬───┤
int A       [====== 4 bytes ======]
int B                       [====== 4 bytes ======]
                                ↑
                      offset 4 is divisible by 4
```

Example with `JAVA_INT`:

```java
long size = ValueLayout.JAVA_INT.byteSize();         // 4
long align = ValueLayout.JAVA_INT.byteAlignment();  // 4
```

### 4.1. byteAlignment Must Be a Power of 2

You can adjust the alignment constraint with `withByteAlignment(long)`:

```java
ValueLayout.OfInt unaligned = ValueLayout.JAVA_INT.withByteAlignment(1);
ValueLayout.OfInt moreStrict = ValueLayout.JAVA_INT.withByteAlignment(8);
```

Values 1, 2, 4, 8, 16... are valid powers of 2. A value like 3 is rejected with `IllegalArgumentException`.

Increasing alignment does not turn a 4-byte `int` into 8 bytes; it only enforces a **stricter address alignment requirement**. If a format requires 4 bytes of data plus 4 bytes of padding, you must describe the 4 bytes of padding **separately**, not modify `byteAlignment` assuming the size grows automatically.

### 4.2. Checking the Actual Address, Not Just the Offset

For a native segment, a valid access address must satisfy:

```text
(segment.address() + offset) % layout.byteAlignment() == 0
```

For a heap segment, you cannot rely on a physical address like native memory; the API imposes a maximum alignment constraint based on the backing array type. `segment.maxByteAlignment()` reports the maximum alignment supported at the start of the segment.

```java
if (segment.maxByteAlignment() < layout.byteAlignment()) {
    throw new IllegalArgumentException("Segment is not sufficiently aligned");
}
```

This is a fragment in a context where `segment` and `layout` are defined. It checks alignment of the **segment start**; when accessing fields at other offsets, those offsets must also be compatible with the value layout's alignment.

## 5. Padding: Positioned Bytes Not Used as Values

**Padding** reserves space so that subsequent fields sit at required positions or so that a structure has the right stride when repeated in an array.

Illustrative example for a structure with a 1-byte `kind` and a 4-byte `value`:

```text
byte offset    0        1   2   3        4   5   6   7
              ┌───────┬────────────┬────────────────────┐
              │ kind  │  padding   │       value        │
              │1 byte │  3 bytes   │       4 bytes      │
              └───────┴────────────┴────────────────────┘
```

Created via the API:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

MemoryLayout tagged = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("value")
);

System.out.println(tagged.byteSize());      // 8
System.out.println(tagged.byteAlignment()); // 4
```

**The unit of `paddingLayout(3)` in Java 27 is 3 bytes.** Do not confuse it with three bits or three `int` elements.

Padding is not a business data field; you should not depend on the bit contents of padding bytes when comparing objects, encoding data, or computing checksums unless the protocol defines explicit rules.

### 5.1. structLayout Does Not Insert Padding Automatically

The following call is **invalid**:

```java
// IllegalArgumentException: JAVA_INT starts at offset 1.
// MemoryLayout bad = MemoryLayout.structLayout(
//         ValueLayout.JAVA_BYTE,
//         ValueLayout.JAVA_INT
// );
```

Because `JAVA_INT` has alignment 4, yet sequential placement puts it at offset 1, the factory rejects the structure.

The proper way when an aligned layout is needed:

```java
MemoryLayout aligned = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("value")
);
```

Another proper approach, **if the format is genuinely packed**, is to use unaligned layouts:

```java
MemoryLayout packed = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("kind"),
        ValueLayout.JAVA_INT_UNALIGNED.withName("value")
);

System.out.println(packed.byteSize());      // 5
System.out.println(packed.byteAlignment()); // 1
```

Do not pick the packed version just to dodge an exception if you are describing an ABI-aligned C struct. The layout must **match the real data**, not merely "run without throwing."

## 6. StructLayout: Fields with Cumulative Offsets

`MemoryLayout.structLayout(...)` places members **contiguously in the exact order** declared; total size equals the sum of the members' `byteSize()`.

A 12-byte header layout:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

StructLayout header = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("type"), // offset 0
        MemoryLayout.paddingLayout(3),          // offsets 1..3
        ValueLayout.JAVA_INT.withName("length"),// offsets 4..7
        ValueLayout.JAVA_SHORT.withName("flags"), // offsets 8..9
        MemoryLayout.paddingLayout(2)           // offsets 10..11
);

System.out.println(header.byteSize());      // 12
System.out.println(header.byteAlignment()); // 4
```

Representation:

```text
Offset:   0     1 2 3      4 5 6 7         8 9       10 11
        ┌──────┬─────────┬───────────────┬─────────┬─────────┐
        │ type │ padding │ length: int   │ flags   │ padding │
        │ 1B   │ 3B      │ 4B            │ short 2B│ 2B      │
        └──────┴─────────┴───────────────┴─────────┴─────────┘
                           size = 12B; alignment = 4B
```

**Tail padding** at the end makes the size 12 divisible by alignment 4, so consecutive elements in an array maintain the same alignment. For another type, compute padding from the real data/ABI rather than assuming "every struct is a multiple of 8."

### 6.1. Computing Field Offsets from the Layout

Do not scatter hardcoded numbers like 4 and 8 throughout your code once you have a layout:

```java
import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

long typeOffset = header.byteOffset(groupElement("type"));
long lengthOffset = header.byteOffset(groupElement("length"));
long flagsOffset = header.byteOffset(groupElement("flags"));

System.out.println(typeOffset);   // 0
System.out.println(lengthOffset); // 4
System.out.println(flagsOffset);  // 8
```

When you modify the layout definition, looking up offsets via `groupElement(...)` reduces the risk of stale constants.

`groupElement("length")` selects a member by **layout name**, not by Java variable name. If `withName("length")` was not called on the field, that name does not exist to look up.

### 6.2. Allocating Data with Arena.allocate(layout)

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment memory = arena.allocate(header);
    System.out.println(memory.byteSize()); // 12
}
```

`arena.allocate(header)` uses the layout's size and alignment information to request an appropriate native memory region. **The layout remains just a description**, while `memory` is the actual read/write region. `Arena.ofConfined()` provides an explicit closing lifecycle for the segment.

## 7. ValueLayout.withOrder: Byte Order Is Independent of Alignment

For multi-byte values, there are two common byte orders:

- `ByteOrder.BIG_ENDIAN`: most significant byte first.
- `ByteOrder.LITTLE_ENDIAN`: least significant byte first.

For example, hex `0x01020304` occupies 4 bytes:

```text
BIG_ENDIAN:       01 02 03 04
LITTLE_ENDIAN:    04 03 02 01
```

Creating specific layouts:

```java
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

ValueLayout.OfInt networkInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

ValueLayout.OfInt littleInt =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.LITTLE_ENDIAN);
```

`withOrder(...)` does not alter the 4-byte size or 4-byte alignment. It changes how byte ordering is interpreted during reads and writes.

### 7.1. Do Not Rely on nativeOrder for Wire Formats

If a file or protocol specifies big-endian, write it explicitly:

```java
ValueLayout.OfInt lengthField =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);
```

Using default `JAVA_INT` can produce different bytes when run on machines with a different native byte order. Conversely, when describing memory defined by a native ABI, `ByteOrder.nativeOrder()` is usually meaningful, though you must still verify C type layouts and padding.

### 7.2. Signed and Unsigned

`JAVA_INT` uses Java's `int` carrier, so retrieved values are **signed 32-bit**. A C `uint32_t` field is also 32 bits but interpreted as unsigned.

```java
int raw = 0xFFFFFFFF;
long unsigned = Integer.toUnsignedLong(raw);

System.out.println(unsigned); // 4294967295
```

Do not alter `byteSize()` or `byteOrder()` just because you want an unsigned interpretation; interpret the **bit pattern** according to the proper value domain. For `uint16_t`, you can use `Short.toUnsignedInt(shortValue)`.

## 8. Direct Access via MemorySegment.get/set

For single values, creating a `VarHandle` is not strictly necessary:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

ValueLayout.OfInt bigEndian =
        ValueLayout.JAVA_INT.withOrder(ByteOrder.BIG_ENDIAN);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(8, 4);

    segment.set(bigEndian, 0L, 0x01020304);
    segment.set(ValueLayout.JAVA_INT, 4L, 27);

    System.out.println(segment.get(bigEndian, 0L)); // 16909060
    System.out.println(segment.get(ValueLayout.JAVA_INT, 4L)); // 27

    System.out.printf("%02X %02X%n",
            Byte.toUnsignedInt(segment.get(ValueLayout.JAVA_BYTE, 0)),
            Byte.toUnsignedInt(segment.get(ValueLayout.JAVA_BYTE, 1)));
    // 01 02
}
```

Allocating 8 bytes with 4-byte alignment satisfies two `int` operations at offsets 0 and 4.

**Do not read uninitialized padding assuming its contents are zero.** Initialize the memory region or required fields per contract, especially before exporting bytes outside the system.

### 8.1. Reading a Packed int at an Odd Offset

```java
import java.lang.foreign.Arena;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;

var packedInt = ValueLayout.JAVA_INT_UNALIGNED
        .withOrder(ByteOrder.BIG_ENDIAN);

try (Arena arena = Arena.ofConfined()) {
    var segment = arena.allocate(5, 1);

    segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 7);
    segment.set(packedInt, 1, 0x11223344);

    System.out.println(segment.get(packedInt, 1)); // 287454020
}
```

At offset 1, `JAVA_INT` with alignment 4 does not fit, whereas `JAVA_INT_UNALIGNED` with alignment 1 permits ordinary reads and writes.

**Do not assume** all atomic or volatile operations work on unaligned layouts; `VarHandle` access-mode support depends on alignment.

## 9. VarHandle: Accessing Fields by Layout Path

When a struct has multiple fields, you can derive `VarHandle` instances from layout paths instead of computing offsets manually:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

MemoryLayout record = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("id"),
        ValueLayout.JAVA_LONG.withName("timestamp")
);
```

**The snippet above is incorrect if constructed directly:** `JAVA_LONG` has alignment 8, yet it lies at offset 4. Fix it with padding:

```java
MemoryLayout record = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("id"),
        MemoryLayout.paddingLayout(4),
        ValueLayout.JAVA_LONG.withName("timestamp")
);

VarHandle idHandle = record.varHandle(groupElement("id"));
VarHandle tsHandle = record.varHandle(groupElement("timestamp"));
```

Both handles use the basic coordinate signature:

```text
VarHandle.get(MemorySegment segment, long baseOffset)
VarHandle.set(MemorySegment segment, long baseOffset, <value of matching carrier>)
```

Access example:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(record);

    idHandle.set(data, 0L, 42);
    tsHandle.set(data, 0L, 123456789L);

    int id = (int) idHandle.get(data, 0L);
    long timestamp = (long) tsHandle.get(data, 0L);

    System.out.println(id + ", " + timestamp); // 42, 123456789
}
```

`baseOffset` is the starting position of a layout instance within the segment. The handle automatically adds the offset of the `id` or `timestamp` field.

### 9.1. Why Use VarHandle Instead of Just get/set?

- Describes the data structure **in one place**.
- Uses field names instead of repeating numeric offsets.
- Supports **layout paths** traversing structs, unions, and sequences.
- Can reuse one handle across many similar records in the same segment.
- With sufficiently aligned layouts, stronger `VarHandle` access modes beyond plain `get/set` may be available, depending on API and platform constraints.

Do not blindly use `compareAndSet` on every layout; an **unaligned VarHandle** only supports suitable access modes and may not support atomic operations.

## 10. SequenceLayout: Arrays of Elements with the Same Layout

When you have N identical elements, use `MemoryLayout.sequenceLayout(N, elementLayout)`.

Example array of three 2D points:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.SequenceLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

StructLayout point = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
);

SequenceLayout points = MemoryLayout.sequenceLayout(3, point);

System.out.println(point.byteSize());     // 8
System.out.println(points.elementCount()); // 3
System.out.println(points.byteSize());   // 24
System.out.println(points.byteAlignment()); // 4
```

Each point occupies 8 bytes, so points start at offsets 0, 8, and 16.

### 10.1. Layout Paths with Fixed sequenceElement

`PathElement.sequenceElement(i)` selects a specific element in the array:

```java
import static java.lang.foreign.MemoryLayout.PathElement.*;

long secondY = points.byteOffset(
        sequenceElement(1),
        groupElement("y")
);

System.out.println(secondY); // 12
```

Because the second element (index 1) starts at offset 8 and the `y` field is at offset 4 inside a `point`, the total offset is 12.

### 10.2. Open sequenceElement and Dynamic VarHandle Coordinates

You can create a shared handle for all points:

```java
VarHandle xHandle = points.varHandle(
        sequenceElement(),
        groupElement("x")
);

VarHandle yHandle = points.varHandle(
        sequenceElement(),
        groupElement("y")
);
```

An **open path element** adds a dynamic `long` coordinate for the element index. Thus:

```text
xHandle.get(segment, baseOffset, elementIndex)
xHandle.set(segment, baseOffset, elementIndex, intValue)
```

Complete runnable snippet:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(points);

    xHandle.set(data, 0L, 0L, 10);
    yHandle.set(data, 0L, 0L, 20);

    xHandle.set(data, 0L, 1L, 30);
    yHandle.set(data, 0L, 1L, 40);

    System.out.println((int) yHandle.get(data, 0L, 1L)); // 40
}
```

Index `1L` here selects **the second point**, not byte offset 1. The layout knows the 8-byte stride, so the handle calculates the exact address.

`byteOffset(...)` can only return a fixed offset when the path **contains no open path elements**. If you need an index-dependent address, use `VarHandle` or `byteOffsetHandle(...)` as appropriate.

### 10.3. Stride Must Be Compatible with Alignment

For `sequenceLayout(N, elementLayout)`, an element's size (stride) must be divisible by the element layout's own alignment. Otherwise, subsequent elements would not be aligned.

For instance, `structLayout(JAVA_INT, JAVA_BYTE)` has size 5 and alignment 4: it can describe a single struct, but cannot directly serve as a sequence of multiple structs with stride 5 and 4-byte alignment requirement. You need **tail padding** to make the size a multiple of 4:

```java
StructLayout element = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("id"),
        ValueLayout.JAVA_BYTE.withName("kind"),
        MemoryLayout.paddingLayout(3)
);

SequenceLayout many = MemoryLayout.sequenceLayout(10, element);

System.out.println(element.byteSize()); // 8
System.out.println(many.byteSize());    // 80
```

If a **packed** format genuinely specifies a stride of 5, deliberately reduce the alignment of the members and/or layout, while verifying valid read/write behavior and compatibility with the data source.

## 11. UnionLayout: Multiple Interpretations Over the Same Bytes

`MemoryLayout.unionLayout(...)` places all members at **offset 0** of the group. The size of the union is the size of its **largest** member.

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.UnionLayout;
import java.lang.foreign.ValueLayout;

UnionLayout raw32 = MemoryLayout.unionLayout(
        ValueLayout.JAVA_INT.withName("integerValue"),
        ValueLayout.JAVA_FLOAT.withName("floatValue")
);

System.out.println(raw32.byteSize());      // 4
System.out.println(raw32.byteAlignment()); // 4
```

Both fields share the same offset:

```java
import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

System.out.println(raw32.byteOffset(groupElement("integerValue"))); // 0
System.out.println(raw32.byteOffset(groupElement("floatValue")));   // 0
```

This does not mean two independent values reside at two different addresses. Writing to one member alters **the exact same bytes** read by the other member.

### 11.1. Unions in Native Data May Require a Tag

If a C API uses a union with multiple variants, there is usually a `tag` field indicating the active variant. Check the tag before reading the union's bytes with the corresponding variant layout.

Be careful with union alignment, size, and padding; exact representation depends on the ABI and actual C types. Do not infer an arbitrary C union purely from the name `UnionLayout` without verifying the header/ABI.

## 12. Inter-Field Padding vs. Struct Tail Padding Serve Two Purposes

Consider a common C struct:

```c
struct Message {
    unsigned char type;
    unsigned int length;
    unsigned short flags;
};
```

On a **specific ABI** where `unsigned int` is 4 bytes / alignment 4 and `unsigned short` is 2 bytes / alignment 2, the typical layout is:

```text
type   : offset 0, size 1
padding: offset 1, size 3
length : offset 4, size 4
flags  : offset 8, size 2
padding: offset 10, size 2  ← tail padding
total  : size 12, alignment 4
```

Distinction:

- **Internal padding:** ensures the next member is placed at a properly aligned address (three bytes before `length`).
- **Tail padding:** ensures that in an array of multiple `Message` structs, the second element starts at a valid aligned offset (two bytes after `flags`).

In Java:

```java
StructLayout message = MemoryLayout.structLayout(
        ValueLayout.JAVA_BYTE.withName("type"),
        MemoryLayout.paddingLayout(3),
        ValueLayout.JAVA_INT.withName("length"),
        ValueLayout.JAVA_SHORT.withName("flags"),
        MemoryLayout.paddingLayout(2)
);
```

This is an **illustrative layout with explicitly stated assumptions**, not a promise that every C compiler, ABI, or `#pragma pack` option produces the exact same layout.

Do not blindly append tail padding to every struct when unnecessary. When passing data via FFM to a C function, the description must **match precisely** the layout the native library actually expects.

## 13. Heap Segments and Native Segments: Differences in Alignment

A `MemorySegment` can be backed by the **Java heap** or **native** memory.

Creating a heap segment:

```java
import java.lang.foreign.MemorySegment;

MemorySegment heapBytes = MemorySegment.ofArray(new byte[16]);
```

A `byte[]` backing region has a maximum alignment limit of 1 byte under FFM rules. Therefore, with the default 4-byte-aligned `JAVA_INT`, the following call is **invalid** even at offset 0:

```java
// May throw IllegalArgumentException due to alignment.
// int value = heapBytes.get(ValueLayout.JAVA_INT, 0);
```

Use the unaligned variant:

```java
heapBytes.set(ValueLayout.JAVA_INT_UNALIGNED, 0, 27);
System.out.println(heapBytes.get(ValueLayout.JAVA_INT_UNALIGNED, 0)); // 27
```

Or use a heap segment backed by an array with a higher maximum alignment:

```java
MemorySegment heapLongs = MemorySegment.ofArray(new long[2]);
heapLongs.set(ValueLayout.JAVA_INT, 0, 27);
```

**Note:** `maxByteAlignment()` reports the segment's maximum alignment constraint; it does not guarantee a layout fits in size if the segment is too small. Always check both size and alignment.

### 13.1. Native Segments Require Aligned Allocation

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeMemory = arena.allocate(16, 8);

    System.out.println(nativeMemory.byteSize()); // 16
    System.out.println(nativeMemory.maxByteAlignment() >= 8); // true

    nativeMemory.set(ValueLayout.JAVA_LONG, 0, 100L);
}
```

`arena.allocate(16, 8)` requests a 16-byte native memory region starting at an address compatible with 8-byte alignment. With `arena.allocate(layout)`, the allocator obtains alignment directly from the layout.

## 14. Arena Lifecycle: Avoiding Use-After-Free

There are four common arena types:

| Arena | Lifetime | Explicit Close? | Multi-Thread Access? |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Bounded | Yes | Owner thread only |
| `Arena.ofShared()` | Bounded | Yes | Eligible threads |
| `Arena.ofAuto()` | Managed by GC | No | Yes |
| `Arena.global()` | No normal close point | No | Yes |

Proper example:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
    segment.set(ValueLayout.JAVA_INT, 0, 27);

    System.out.println(segment.get(ValueLayout.JAVA_INT, 0)); // 27
} // Closes the arena, invalidating native segments in this scope.
```

Accessing a segment invalidated by closing its arena is rejected (typically `IllegalStateException`), rather than allowing reads from freed memory.

### 14.1. Do Not Pass a Confined Segment to Another Thread

A segment allocated from `Arena.ofConfined()` may only be accessed by the thread that created the arena. Using that segment from another virtual thread or platform thread **is not automatically valid**:

```java
// Pseudocode: segment created from Arena.ofConfined() on thread A.
// Thread.ofVirtual().start(() -> segment.get(JAVA_INT, 0));
// May throw WrongThreadException.
```

If sharing is required, consider `Arena.ofShared()` and design **synchronization for read/write operations**. A shared arena permits valid access from multiple threads, but **does not automatically make updates atomic** and does not prevent data races.

### 14.2. Do Not Use Arena.global for Memory Needing Early Release

`Arena.global()` provides native memory whose lifetime is not reclaimed by a normal `close()` call. Uncontrolled use can keep data alive until the process terminates.

For bounded work, prefer `try-with-resources` with a confined/shared arena, and ensure native libraries **do not retain pointers** beyond the allocated segment's lifetime.

## 15. Safety Checks When Accessing MemorySegment

FFM performs checks on:

1. **Spatial bounds:** access offset and size must lie within the segment.
2. **Temporal bounds:** segment scope must be alive.
3. **Thread confinement:** accessing thread must be allowed by the arena/scope.
4. **Read-only state:** no writes through a read-only segment.
5. **Alignment:** access address satisfies the layout.

Typical errors:

| Issue | Typical Outcome |
| --- | --- |
| Reading outside segment bounds | `IndexOutOfBoundsException` |
| Reading after arena is closed | `IllegalStateException` |
| Using confined segment from another thread | `WrongThreadException` |
| Writing through a read-only segment | `IllegalArgumentException` per access operation contract |
| Failing `byteAlignment` | `IllegalArgumentException` |
| Creating a struct with a member at an unaligned offset | `IllegalArgumentException` immediately on layout creation |
| Accessing `VarHandle` with wrong coordinate type/count | `WrongMethodTypeException` or corresponding type error |
| Using atomic access mode on an unaligned var handle | `UnsupportedOperationException` if mode is unsupported |

Java's checks protect the bounds of **segments known to the runtime**. They do not verify that every pointer provided by native code actually points to live memory or has the size claimed by the application. When linking with C, be especially strict about **native memory ownership** and passed region lengths.

## 16. Alignment and Atomic Access Capabilities with VarHandle

`VarHandle` supports access modes with varying memory guarantees, though not **every var handle from a layout** supports every access mode.

Example:

```java
import java.lang.invoke.VarHandle;

VarHandle alignedInt = ValueLayout.JAVA_INT.varHandle();
VarHandle unalignedInt = ValueLayout.JAVA_INT_UNALIGNED.varHandle();
```

Ordinary `get` and `set` access modes can be used with both, subject to segment bounds, alignment, read-only, and lifetime checks. However:

- With an unaligned layout, `VarHandle` only guarantees ordinary `get`/`set` access modes; other modes such as CAS/volatile may not be supported.
- With a fully aligned layout, stronger modes may be supported per contract.
- Choose memory-ordering and atomic semantics only when the concurrency model genuinely requires them; do not use `getVolatile` or `compareAndSet` just because they sound "stronger."

**Word-tearing risk:** unaligned multi-byte accesses may not be atomic; another thread could observe partially updated inconsistent data if you permit concurrent access without synchronization.

Good practice: check size/alignment against the ABI, pick the right layout, and determine cross-thread access rules before invoking advanced access modes.

## 17. Computing Offsets for Nested Structures

Suppose a record contains a `header` and an array of points:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.SequenceLayout;
import java.lang.foreign.ValueLayout;

StructLayout header = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("count"),
        ValueLayout.JAVA_INT.withName("version")
).withName("header");

StructLayout point = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
).withName("point");

SequenceLayout points = MemoryLayout.sequenceLayout(3, point)
        .withName("points");

StructLayout packet = MemoryLayout.structLayout(
        header,
        points
);

System.out.println(packet.byteSize()); // 8 + 3 * 8 = 32
```

To get the `y` offset of the third point (index 2):

```java
import static java.lang.foreign.MemoryLayout.PathElement.*;

long offset = packet.byteOffset(
        groupElement("points"),
        sequenceElement(2),
        groupElement("y")
);

System.out.println(offset); // 8 + 16 + 4 = 28
```

This lets the **layout compute offsets for you** instead of writing custom `sizeof` calculations and summing manually across the project.

### 17.1. Accessing Nested Arrays with VarHandle

```java
VarHandle y = packet.varHandle(
        groupElement("points"),
        sequenceElement(),
        groupElement("y")
);
```

The handle takes coordinates:

```text
(MemorySegment segment, long baseOffset, long pointIndex)
```

In a snippet with an appropriate `Arena`:

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(packet);
    y.set(data, 0L, 2L, 99);
    System.out.println((int) y.get(data, 0L, 2L)); // 99
}
```

Argument `2L` selects the third element; the actual byte offset is calculated from the layout path.

## 18. C ABI Compatibility: Do Not Equate JAVA_LONG with C long

`ValueLayout.JAVA_INT` and `ValueLayout.JAVA_LONG` describe **Java type sizes**. They do not guarantee that `C int` / `C long` share the same size and alignment on every operating system.

Example **C long**:

- On some 64-bit LP64 ABIs, `long` is typically 8 bytes.
- On the Windows/x64 LLP64 ABI, `long` is typically 4 bytes even though pointers are 8 bytes.

When integrating with native functions, Java FFM provides:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;

MemoryLayout cLong =
        Linker.nativeLinker().canonicalLayouts().get("long");
```

`Linker.canonicalLayouts()` is a mapping table according to **the current native linker's ABI**. It helps select accurate layouts for C scalar types, especially `long`, `size_t`, `wchar_t`, and pointers.

**Note:** Struct/union descriptions also depend on packing options, bit-field rules, alignment overrides, compiler ABI, and definitions in native headers. Do not infer them solely from a Java record. For complex structs, verify `sizeof` and `offsetof` on the C side or use a vetted binding/layout generator.

### 18.1. Addresses and AddressLayout

`ValueLayout.ADDRESS` describes an address/pointer value whose size depends on the platform. The carrier when reading with this layout is `MemorySegment`, not a raw `int` or `long`.

Do not turn arbitrary integers into pointers and read data with a guessed size. Pointers returned by native code may be tied to the library's internal lifecycle, and FFM cannot independently validate the entire native memory region.

## 19. Complete Java 27 Example: 12-Byte Record Layout

The following example compiles with JDK 27, uses standard APIs, and makes no C calls. We design a header with three fields:

- `type` — 1 byte.
- `value` — 4 bytes, **big-endian**.
- `flags` — 2 bytes, **big-endian**.
- Padding ensuring offsets and stride match a 4-byte aligned layout.

Create `MemoryLayoutDemo.java`:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;
import java.nio.ByteOrder;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

public class MemoryLayoutDemo {

    private static final StructLayout HEADER = MemoryLayout.structLayout(
            ValueLayout.JAVA_BYTE.withName("type"),
            MemoryLayout.paddingLayout(3),
            ValueLayout.JAVA_INT
                    .withOrder(ByteOrder.BIG_ENDIAN)
                    .withName("value"),
            ValueLayout.JAVA_SHORT
                    .withOrder(ByteOrder.BIG_ENDIAN)
                    .withName("flags"),
            MemoryLayout.paddingLayout(2)
    );

    private static final VarHandle TYPE =
            HEADER.varHandle(groupElement("type"));

    private static final VarHandle VALUE =
            HEADER.varHandle(groupElement("value"));

    private static final VarHandle FLAGS =
            HEADER.varHandle(groupElement("flags"));

    public static void main(String[] args) {
        System.out.println("Size: " + HEADER.byteSize());
        System.out.println("Alignment: " + HEADER.byteAlignment());

        System.out.println("Offsets: "
                + HEADER.byteOffset(groupElement("type")) + ", "
                + HEADER.byteOffset(groupElement("value")) + ", "
                + HEADER.byteOffset(groupElement("flags")));

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment data = arena.allocate(HEADER);

            // Coordinate 0L is the base offset of the entire struct.
            TYPE.set(data, 0L, (byte) 7);
            VALUE.set(data, 0L, 0x01020304);
            FLAGS.set(data, 0L, (short) 42);

            byte type = (byte) TYPE.get(data, 0L);
            int value = (int) VALUE.get(data, 0L);
            short flags = (short) FLAGS.get(data, 0L);

            System.out.println("type: " + type);
            System.out.println("value: " + value);
            System.out.println("flags: " + flags);

            System.out.printf("value bytes: %02X %02X %02X %02X%n",
                    Byte.toUnsignedInt(data.get(ValueLayout.JAVA_BYTE, 4)),
                    Byte.toUnsignedInt(data.get(ValueLayout.JAVA_BYTE, 5)),
                    Byte.toUnsignedInt(data.get(ValueLayout.JAVA_BYTE, 6)),
                    Byte.toUnsignedInt(data.get(ValueLayout.JAVA_BYTE, 7)));
        }
    }
}
```

Run with JDK 27:

```bash
javac -encoding UTF-8 MemoryLayoutDemo.java
java MemoryLayoutDemo
```

Deterministic output:

```text
Size: 12
Alignment: 4
Offsets: 0, 4, 8
type: 7
value: 16909060
flags: 42
value bytes: 01 02 03 04
```

Explanation:

1. `structLayout` lays out members sequentially; padding is declared **explicitly**, never auto-generated.
2. Overall struct alignment is 4 because the member with the largest requirement is 4-byte-aligned `JAVA_INT`.
3. Offsets of `type`, `value`, and `flags` are 0, 4, and 8 respectively.
4. `arena.allocate(HEADER)` allocates a native segment matching the layout's size and alignment.
5. `VarHandle` instances access fields via `groupElement("...")` and base offset 0.
6. `withOrder(BIG_ENDIAN)` ensures the bytes of `0x01020304` at offsets 4..7 are `01 02 03 04` even if the host machine's native byte order differs.
7. Upon exiting `try-with-resources`, the arena closes and the native memory is no longer validly accessible.
8. Padding is never read, compared, or included in checksums; only defined fields are used.

## 20. Common Mistakes with Layouts and Alignment

| Mistake | Consequence | Appropriate Approach |
| --- | --- | --- |
| Thinking `MemoryLayout` holds data | No memory region to read/write | Allocate/obtain a separate `MemorySegment` |
| Calling `structLayout(JAVA_BYTE, JAVA_INT)` | `int` field starts at offset 1, not 4-byte aligned | Add `paddingLayout(3)` or use unaligned layout if format is packed |
| Assuming `structLayout` adds padding automatically | Wrong size/offset or factory throws exception | Declare padding explicitly per ABI |
| Thinking `byteAlignment(8)` means 8 bytes of data | Confusing size with alignment | Check both `byteSize()` and `byteAlignment()` |
| Using `paddingLayout(24)` to insert 3 bytes | Actually inserts 24 **bytes** | Use `paddingLayout(3)` |
| Using `JAVA_INT` to read a `byte[]` heap segment | Heap backing alignment is insufficient | Use `JAVA_INT_UNALIGNED` or a suitable backing segment |
| Using `JAVA_INT` at offset 1 of a native segment | Unaligned access | Realign the offset or use an unaligned layout matching the format |
| Using `nativeOrder()` for big-endian network data | Wire bytes differ across platforms | Use `withOrder(BIG_ENDIAN)` |
| Hardcoding all offsets as constants | Error-prone when layouts change | Use `byteOffset`/layout paths |
| Using `byteOffset` with an open `sequenceElement()` | Offset has no concrete index | Use `VarHandle`/`byteOffsetHandle` |
| Forgetting tail padding when creating a sequence of a 5-byte/align-4 struct | Stride is not aligned | Add tail padding or describe packed layout properly |
| Reading/writing a segment after the arena closes | No longer has a valid lifetime | Keep data within the arena's scope |
| Passing a confined segment to another thread | Violates thread confinement | Use a shared arena or transfer data via suitable APIs |
| Assuming a shared arena eliminates data races | Competing reads/writes still occur | Synchronize or use appropriate access modes |
| Using atomic access modes on an unaligned VarHandle | Mode unsupported | Use proper alignment and read the contract |
| Treating `JAVA_LONG` as always equivalent to `C long` | Wrong on certain ABIs | Use canonical layouts / ABI metadata |
| Accessing memory via a native-provided pointer without checks | Can compromise native memory safety | Verify size, ownership, and lifetime |
| Confusing `JAVA_CHAR` with C `char` | Java char is 2 bytes; C char is typically 1 byte | Choose layout per C ABI and character encoding |
| Using `==` to compare layouts | Compares identity instead of layout characteristics | Use `equals` |

## 21. Pre-Project Checklist for Using FFM MemoryLayout

1. **Where does the memory come from?** Java heap, native arena, memory-mapped file, or a pointer from a C library?
2. **Is there an official data layout?** Obtained from a protocol specification, native header, or vetted schema.
3. **What are each field's type and byte count?** Distinguish Java primitives from C scalar types per ABI.
4. **Is byte order specified?** Use `withOrder(...)` for exchanged data if needed.
5. **What is each field's alignment?** Measured in bytes and powers of 2; do not assume every field is packed.
6. **Does the struct need internal/tail padding?** Declare `paddingLayout(n)` with the exact byte count.
7. **Is there an array of structs?** Ensure stride is divisible by the element layout's alignment.
8. **Can `byteOffset(...)` be used?** For dynamic indices, use open layout paths and `VarHandle`.
9. **Who allocates and frees the resource?** Define owner/lifetime with an Arena or the native library's contract.
10. **Is it used across multiple threads?** Confined or shared arena; is synchronization needed?
11. **Are accesses within bounds?** Check segment size and array indices.
12. **Are atomic operations required?** Check alignment and supported access modes; do not assume unaligned atomics.
13. **Is there unsigned data?** Interpret values properly, e.g., `Integer.toUnsignedLong`.
14. **Are native pointers used?** Verify ownership, ABI, and true length of the memory region.
15. **Has it been tested on the target platform?** Check size/offset/alignment against C sources or protocol and run integration tests.

**Remember:** `MemoryLayout` describes **the shape of bytes**; `ValueLayout` describes **one value and how to decode its bytes**; `byteAlignment` constrains **address placement**; `paddingLayout` inserts **necessary empty bytes**; `MemorySegment` is the **actual data region**. In Java 27, combining these with `Arena` expresses off-heap layouts clearly while maintaining bounds and lifetime checks.

## 22. Official Java SE 27 Documentation

- [`MemoryLayout` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html): layout structure, size, alignment, paths, struct/union/sequence/padding, and VarHandle.
- [`ValueLayout` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html): carrier, byte order, built-in aligned/unaligned layouts.
- [`StructLayout` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/StructLayout.html): sequential field groups, names, and byte alignment.
- [`SequenceLayout` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SequenceLayout.html): element count/stride and sequential access.
- [`UnionLayout` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/UnionLayout.html): members sharing the same starting offset.
- [`MemorySegment` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): get/set, alignment, maxByteAlignment, bounds, and scope.
- [`Arena` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): allocating native memory and managing lifetime/confinement.
- [`Linker` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): ABI, canonical layouts, C scalar types, and native linking.
- [`VarHandle` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): data access and access modes.
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): goals and finalized FFM features.
