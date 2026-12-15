# MemoryLayout, StructLayout, and SequenceLayout for Describing Native Data Structures

## Objectives

When working with the Foreign Function & Memory API (FFM), Java can read and write data outside the Java heap through `MemorySegment`. For simple memory regions, each value can be accessed with `ValueLayout`. However, when memory contains complex structures such as a C `struct` or an array of structures, manually calculating every offset is error-prone and hard to maintain.

`MemoryLayout` describes the shape of data in memory. The three central concepts of this lesson are:

- `MemoryLayout`: the foundational type for describing size, alignment, and data structure.
- `StructLayout`: describes members of different types placed consecutively, similar to a `struct` in C.
- `SequenceLayout`: describes a repeated element layout, similar to a native array.

The FFM API has been an official API since JDK 22 per JEP 454 and remains the current API in Java SE 27. The examples in this article use the stable API without needing to enable preview features.

## What Does MemoryLayout Describe?

A memory layout describes how to interpret the bytes in a `MemorySegment`. The layout provides information so the program knows:

- How many bytes a value occupies.
- What level of alignment the memory requires.
- At which offset each field resides.
- What members a structure contains.
- How many times an element is repeated.

Layouts are immutable objects and can be reused. Typically, shared layouts should be declared as `static final` constants.

### Common Layout Types

| Type | Purpose | Example |
|---|---|---|
| `ValueLayout` | Describes a single value such as an integer, floating-point number, or address | `ValueLayout.JAVA_INT` |
| `PaddingLayout` | Describes padding bytes that carry no application data | `MemoryLayout.paddingLayout(3)` |
| `StructLayout` | Describes members of different types laid out consecutively | `MemoryLayout.structLayout(...)` |
| `SequenceLayout` | Describes an element layout repeated a fixed number of times | `MemoryLayout.sequenceLayout(10, elementLayout)` |
| `UnionLayout` | Describes members sharing the same starting offset, similar to a `union` in C | `MemoryLayout.unionLayout(...)` |

Both `StructLayout` and `SequenceLayout` are composite forms of `MemoryLayout`. This article focuses on structs and arrays and does not cover `UnionLayout` in detail.

## Size and Alignment

Two properties to check when describing native data are:

- `byteSize()`: total size of the layout, in bytes.
- `byteAlignment()`: alignment requirement of the layout, in bytes.

Example:

~~~java
long intSize = ValueLayout.JAVA_INT.byteSize();       // 4
long intAlignment = ValueLayout.JAVA_INT.byteAlignment(); // 4
~~~

With standard value layouts, the size and natural alignment generally correspond to the Java type. For instance, `JAVA_INT` has a 4-byte size and 4-byte alignment. The size of `ValueLayout.ADDRESS` is platform-dependent because pointers can have different sizes across different architectures.

Alignment is a requirement on the starting address of data. For example, a layout with 4-byte alignment requires the access address to be a multiple of 4. Proper alignment can affect performance and the access modes supported by `VarHandle`.

## StructLayout: Describing a Structure with Multiple Fields

`StructLayout` represents a group of members laid out consecutively. Each member can be a `ValueLayout`, a `SequenceLayout`, another `StructLayout`, or another composite layout.

For example, the following C structure has two integer fields:

~~~c
struct Point {
    int x;
    int y;
};
~~~

This structure can be described in Java:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

static final StructLayout POINT = MemoryLayout.structLayout(
    ValueLayout.JAVA_INT.withName("x"),
    ValueLayout.JAVA_INT.withName("y")
).withName("Point");
~~~

The two members are placed in declaration order:

| Member | Offset | Size |
|---|---:|---:|
| `x` | 0 | 4 bytes |
| `y` | 4 | 4 bytes |

Therefore, `POINT.byteSize()` is 8 bytes and `POINT.byteAlignment()` is 4 bytes.

### Naming Members

`withName("x")` attaches a name to a field's layout. This name can be used in a layout path to select the field to access:

~~~java
long yOffset = POINT.byteOffset(
    MemoryLayout.PathElement.groupElement("y")
); // 4
~~~

Field names allow code to express operations in terms of the data structure rather than remembering numeric offsets. If access by name is not needed, a member can be selected by index using `groupElement(long)`.

### StructLayout Does Not Automatically Insert ABI Padding

This is a critical point when describing C structures. `structLayout(...)` places members back-to-back and the struct's size equals the sum of its members' sizes. The API does not infer and insert padding gaps according to a specific C compiler's rules.

For example, consider the C structure:

~~~c
#include <stdint.h>

struct TaggedValue {
    int8_t kind;
    int32_t value;
};
~~~

On a common ABI where `int8_t` alignment is 1 byte and `int32_t` alignment is 4 bytes, the compiler typically places `value` at offset 4. Three bytes of padding appear between the two fields. That padding can be described explicitly:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;

static final StructLayout TAGGED_VALUE = MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE.withName("kind"),
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT.withName("value")
).withName("TaggedValue");
~~~

The layout has the following positions:

| Component | Starting offset | Size |
|---|---:|---:|
| `kind` | 0 | 1 byte |
| padding | 1 | 3 bytes |
| `value` | 4 | 4 bytes |

The total size is 8 bytes. The natural alignment of the struct is 4 bytes because the member with the largest alignment requirement is `JAVA_INT`.

Trailing padding at the end of a struct may also be necessary so that each element's size in an array satisfies the struct's alignment. The following illustrative example describes a structure with `int8_t tag`, `int32_t count`, `int16_t flags`, under a common ABI with alignments of 1, 4, and 2 bytes respectively:

~~~java
static final StructLayout RECORD = MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE.withName("tag"),
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT.withName("count"),
    ValueLayout.JAVA_SHORT.withName("flags"),
    MemoryLayout.paddingLayout(2)
).withName("Record");
~~~

The offsets are 0, 4, and 8 respectively; the total size is 12 bytes. The trailing padding keeps the element size a multiple of the 4-byte alignment. This is an example for a specific ABI, not a struct sizing rule that applies across all platforms.

When integrating with a native library, identify the exact ABI, compiler, architecture, and actual C declarations. Padding and alignment rules can vary across platforms or compiler configurations. Do not infer native layouts solely from Java type names.

If a C field uses an unsigned type such as `uint8_t` or `uint16_t`, the layout still describes the exact byte count using `JAVA_BYTE` or `JAVA_SHORT`, though the corresponding Java carrier is a signed type. When an unsigned numeric value is needed, convert using `Byte.toUnsignedInt(...)` or `Short.toUnsignedInt(...)` after reading.

## SequenceLayout: Describing an Array of Same-Type Elements

`SequenceLayout` describes an element layout repeated a defined number of times. Basic creation:

~~~java
SequenceLayout integers =
    MemoryLayout.sequenceLayout(10, ValueLayout.JAVA_INT);
~~~

The layout above describes 10 consecutive integers. Each element has a size of 4 bytes, so the entire sequence has a size of 40 bytes.

Useful methods:

- `elementLayout()`: gets the layout of a single element.
- `elementCount()`: gets the number of elements.
- `withElementCount(n)`: creates a new layout with a different element count.
- `byteSize()`: gets the total size of the sequence.

Two-dimensional arrays can be described using nested sequences:

~~~java
SequenceLayout matrix = MemoryLayout.sequenceLayout(
    3,
    MemoryLayout.sequenceLayout(4, ValueLayout.JAVA_DOUBLE)
);
~~~

This is an array of 3 rows, each containing 4 `double` values. The total size is 3 × 4 × 8 = 96 bytes.

### Array of Structs

By combining `SequenceLayout` with `StructLayout`, we can describe an array of native structures:

~~~java
static final SequenceLayout POINTS =
    MemoryLayout.sequenceLayout(10, POINT).withName("points");
~~~

If `POINT` has a size of 8 bytes, `POINTS` has a size of 80 bytes. Each element of the sequence is a `Point` struct containing two fields `x` and `y`.

You can check the offset of field `y` in the third element (index 2):

~~~java
long offset = POINTS.byteOffset(
    MemoryLayout.PathElement.sequenceElement(2),
    MemoryLayout.PathElement.groupElement("y")
); // 2 * 8 + 4 = 20
~~~

The layout path starts from the sequence, selects the third element, and then selects the member named `y`. As a result, the code avoids scattered manual offset arithmetic with multiplications and additions.

## Accessing Fields with VarHandle and Layout Paths

`MemoryLayout.varHandle(...)` creates a `VarHandle` to read or write the selected field in a layout. A layout path describes the path through the structure:

- `PathElement.sequenceElement()`: selects an arbitrary element in a sequence; the index will be passed when invoking the VarHandle.
- `PathElement.sequenceElement(index)`: selects the element at a fixed index.
- `PathElement.groupElement("field")`: selects a member in a struct or group by name.

The example below creates VarHandles to access `x` and `y` of each element in the `Point` array:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.SequenceLayout;
import java.lang.invoke.VarHandle;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;
import static java.lang.foreign.MemoryLayout.PathElement.sequenceElement;

static final VarHandle X_HANDLE = POINTS.varHandle(
    sequenceElement(),
    groupElement("x")
);

static final VarHandle Y_HANDLE = POINTS.varHandle(
    sequenceElement(),
    groupElement("y")
);
~~~

Because `sequenceElement()` is an open path element, the VarHandle takes the coordinates `MemorySegment`, base offset, and element index. It can be used as follows:

~~~java
X_HANDLE.set(segment, 0L, 2L, 100);
int x = (int) X_HANDLE.get(segment, 0L, 2L);
~~~

Where:

- `segment` is the memory region containing the `Point` array.
- `0L` is the base offset within the segment.
- `2L` is the element index in the sequence.
- `100` is the value to write into field `x`.

You can declare VarHandles as `static final` for reuse instead of recreating the handle on every read or write.

## Complete Example: Allocating and Accessing a Native Point Array

The following example creates an off-heap memory region for 10 `Point` structs, writes both coordinates, and reads them back. The layouts are declared once, while memory lifetime is managed by `Arena`.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SequenceLayout;
import java.lang.foreign.StructLayout;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.VarHandle;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;
import static java.lang.foreign.MemoryLayout.PathElement.sequenceElement;

public class PointArrayExample {

    private static final StructLayout POINT = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
    ).withName("Point");

    private static final SequenceLayout POINTS =
        MemoryLayout.sequenceLayout(10, POINT).withName("points");

    private static final VarHandle X_HANDLE =
        POINTS.varHandle(sequenceElement(), groupElement("x"));

    private static final VarHandle Y_HANDLE =
        POINTS.varHandle(sequenceElement(), groupElement("y"));

    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(POINTS);

            for (long i = 0; i < POINTS.elementCount(); i++) {
                X_HANDLE.set(segment, 0L, i, (int) i);
                Y_HANDLE.set(segment, 0L, i, (int) (i * 10));
            }

            for (long i = 0; i < POINTS.elementCount(); i++) {
                int x = (int) X_HANDLE.get(segment, 0L, i);
                int y = (int) Y_HANDLE.get(segment, 0L, i);
                System.out.printf("Point(%d): x=%d, y=%d%n", i, x, y);
            }
        }
    }
}
~~~

Output:

~~~text
Point(0): x=0, y=0
Point(1): x=1, y=10
Point(2): x=2, y=20
Point(3): x=3, y=30
Point(4): x=4, y=40
Point(5): x=5, y=50
Point(6): x=6, y=60
Point(7): x=7, y=70
Point(8): x=8, y=80
Point(9): x=9, y=90
~~~

In this example:

1. `POINT` describes a struct containing two integers.
2. `POINTS` describes 10 consecutive structs.
3. The two VarHandles select fields by layout path, eliminating manual offset calculations.
4. `arena.allocate(POINTS)` allocates sufficient bytes and alignment according to the layout.
5. Upon exiting the `try` block, the arena closes and the memory is released; do not continue using the segment after that point.

The example uses `Arena.ofConfined()` because all reads and writes occur on the same thread. If you need to share the segment across multiple threads, choose an arena with an appropriate shared scope and follow data synchronization rules.

## Comparing StructLayout and SequenceLayout

| Criterion | StructLayout | SequenceLayout |
|---|---|---|
| Shape | Group of members that may have different types | Repetition of an element layout |
| Ordering | Members lie consecutively | Elements lie sequentially by index |
| Size | Sum of member sizes, including declared padding | Element size multiplied by count |
| Common C equivalent | `struct` | Array |
| Access by name | Can use `groupElement("field")` | No individual field names; select elements with `sequenceElement` |
| Composition | Can contain sequences or other structs | Can repeat structs or other sequences |

In practice, the two layout types are often combined: `StructLayout` describes a single record, while `SequenceLayout` describes an array of those records.

## Important Considerations When Describing Native Data

- **ABI match:** C type sizes, alignment, and padding depend on the platform, compiler, and ABI. Inspect headers, library documentation, or binding code generated from headers.
- **Explicit padding:** Insert `MemoryLayout.paddingLayout(n)` at the exact positions where the native structure has gaps. Do not assume `structLayout` automatically inserts padding.
- **Alignment:** Check `byteAlignment()` and field offsets. You can use `withByteAlignment(n)` to specify required alignment constraints; this method does not insert padding bytes automatically.
- **Address type:** `ValueLayout.ADDRESS` has a platform-dependent size. Do not assume all pointers have a fixed size across all architectures.
- **Byte order:** For native data, use the ABI's byte order. When reading binary formats with a specified byte order, create a value layout with `withOrder(ByteOrder.BIG_ENDIAN)` or `withOrder(ByteOrder.LITTLE_ENDIAN)`.
- **Bounds and lifetime:** Layouts describe structure, but they do not replace the bounds and lifetime checks of `MemorySegment`. Segments are still subject to size limits and the arena's lifetime.
- **Do not confuse layouts with Java objects:** `StructLayout` does not create a Java object or automatically convert data into a record/class. It only describes how to interpret bytes within a segment.

## Choosing a Layout by Data Structure

| Data to describe | How to construct |
|---|---|
| A native integer | `ValueLayout.JAVA_INT` |
| A struct with fields `x`, `y` | `MemoryLayout.structLayout(...)` |
| An array of 100 integers | `MemoryLayout.sequenceLayout(100, ValueLayout.JAVA_INT)` |
| An array of 10 `Point` structs | `MemoryLayout.sequenceLayout(10, POINT)` |
| A 3 × 4 matrix of `double` values | Nested sequences |
| A struct with gaps between fields | `structLayout` combined with `paddingLayout` |

## References

- [JEP 454 – Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [MemoryLayout – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [StructLayout – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/StructLayout.html)
- [SequenceLayout – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/SequenceLayout.html)
- [ValueLayout – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/ValueLayout.html)
- [MemorySegment – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html)
- [Oracle Core Libraries Guide, Java SE 27 – Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html)
