# Padding, Offset, and Alignment When Mapping C Structs to Java

## Foreign Memory in Modern Java

The Foreign Function & Memory (FFM) API lets Java describe and access off-heap memory as well as link with native functions. This API was finalized in JDK 22 under JEP 454 and continues as an official API in current JDKs. The examples below use `java.lang.foreign` with `MemoryLayout`, `MemorySegment`, `Arena`, and `Linker`; no preview flag is needed on JDK 22 or later.

When Java reads or writes a C structure (`struct`), both sides must interpret memory in the same way. The C compiler determines the size, alignment, and position of each field according to the ABI (Application Binary Interface), architecture, operating system, and compiler options. Java must describe that exact layout using `MemoryLayout`. If an offset or size is wrong, Java might read the wrong field, overwrite adjacent data, or pass a malformed structure to a native function.

## 1. Size, Offset, Alignment, and Padding

These four concepts describe different aspects of memory layout:

| Concept | Meaning |
| --- | --- |
| Size (`byteSize`) | The number of bytes occupied by a field or an entire structure. |
| Offset (`byteOffset`) | The number of bytes from the start of the structure to the starting position of a field. |
| Alignment (`byteAlignment`) | The requirement that a starting address be a multiple of a specific number of bytes. For example, alignment 4 means the address must be divisible by 4. |
| Padding | Cushion bytes placed by the compiler between fields or at the end of a structure to satisfy alignment and structure size requirements. |

Suppose a common ABI has the following characteristics:

- `char`: size 1 byte, alignment 1.
- `int`: size 4 bytes, alignment 4.
- `short`: size 2 bytes, alignment 2.

Given the C structure:

```c
struct Record {
    char kind;
    int id;
    short score;
};
```

The compiler typically places the fields as follows:

| Component | Offset | Size | Reason |
| --- | ---: | ---: | --- |
| `kind` | 0 | 1 | The first field starts at byte 0. |
| Padding | 1 | 3 | Advances `id` to offset 4, a multiple of 4. |
| `id` | 4 | 4 | Starts at a 4-byte aligned address. |
| `score` | 8 | 2 | Offset 8 satisfies alignment 2. |
| Trailing padding | 10 | 2 | Brings structure size to 12, a multiple of the struct alignment of 4. |

Thus, in this ABI example, `sizeof(struct Record)` is 12 bytes and the struct's alignment is 4 bytes. Trailing padding is just as important as padding between fields: when creating an array of `struct Record`, the next element starts after all 12 bytes of the current element.

These numbers only illustrate one common ABI. The C language does not guarantee the same sizes and alignments on every platform; compilers can also alter layouts under special packing or alignment options.

## 2. Describing a Struct with MemoryLayout

`MemoryLayout.structLayout(...)` creates a `StructLayout` in which components are placed consecutively in declaration order. This factory **does not automatically insert padding** to align the next component. If the current offset does not satisfy the next component's alignment, layout creation can fail. To accurately describe a C struct, insert `MemoryLayout.paddingLayout(byteSize)` where padding is needed.

`PaddingLayout` has a natural alignment of 1. It occupies the exact declared number of bytes without increasing the struct's alignment. The alignment of a typical group layout is the largest alignment among its components.

Explicit layout for the `Record` example above:

```java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

MemoryLayout RECORD_LAYOUT = MemoryLayout.structLayout(
    ValueLayout.JAVA_BYTE.withName("kind"),
    MemoryLayout.paddingLayout(3),
    ValueLayout.JAVA_INT.withName("id"),
    ValueLayout.JAVA_SHORT.withName("score"),
    MemoryLayout.paddingLayout(2)
);

long size = RECORD_LAYOUT.byteSize();
long alignment = RECORD_LAYOUT.byteAlignment();
long idOffset = RECORD_LAYOUT.byteOffset(groupElement("id"));
long scoreOffset = RECORD_LAYOUT.byteOffset(groupElement("score"));

// size = 12, alignment = 4, idOffset = 4, scoreOffset = 8
```

The `JAVA_BYTE`, `JAVA_INT`, and `JAVA_SHORT` layouts fit the stated ABI example. When mapping real C programs across multiple platforms, retrieve C type layouts from the native linker instead of assuming C types always have the same size as similarly named Java types.

## 3. Using Canonical Layouts from the Native Linker

`Linker.nativeLinker().canonicalLayouts()` returns a mapping from data type names of the current native ABI to their corresponding layouts. The native linker guarantees layouts for fundamental C types such as `char`, `short`, `int`, `long`, `long long`, `float`, `double`, `size_t`, `wchar_t`, and `void*`.

This is especially important for `long` and `size_t`. For instance, C `long` can be 8 bytes on Linux/x64 but 4 bytes on Windows/x64; `size_t` also depends on a 32-bit or 64-bit data model. Using `ValueLayout.JAVA_LONG` for C `long` on every platform is inaccurate.

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;

import java.util.Map;

Map<String, MemoryLayout> C_TYPES = Linker.nativeLinker().canonicalLayouts();

MemoryLayout C_CHAR = C_TYPES.get("char");
MemoryLayout C_INT = C_TYPES.get("int");
MemoryLayout C_SHORT = C_TYPES.get("short");
MemoryLayout C_LONG = C_TYPES.get("long");
MemoryLayout C_SIZE_T = C_TYPES.get("size_t");
```

The layouts in the map carry sizes, alignments, and properties appropriate for the running ABI. This map is not a fixed lookup table for every operating system; it describes the native platform currently used by the JVM.

## 4. Computing Padding from Each Field's Alignment

For a regular struct without special packing or alignment attributes, padding before each field can be calculated using the formula:

\[
padding = (alignment - (offset \bmod alignment)) \bmod alignment
\]

After inserting padding, the field begins at an offset that is a multiple of the required alignment. Once all fields have been added, calculate trailing padding so that the total size is a multiple of the struct's alignment.

The helper example below builds the `Record` layout from the ABI's canonical layouts. The helper assumes the struct's alignment equals the largest alignment among its fields, which holds for ordinary structs not modified by compiler-specific attributes:

```java
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

static final Map<String, MemoryLayout> C_TYPES =
    Linker.nativeLinker().canonicalLayouts();

static long paddingFor(long offset, long alignment) {
    return (alignment - (offset % alignment)) % alignment;
}

static long addField(
        List<MemoryLayout> members,
        long offset,
        MemoryLayout field) {

    long padding = paddingFor(offset, field.byteAlignment());
    if (padding > 0) {
        members.add(MemoryLayout.paddingLayout(padding));
        offset += padding;
    }

    members.add(field);
    return offset + field.byteSize();
}

static MemoryLayout recordLayout() {
    MemoryLayout kind = C_TYPES.get("char").withName("kind");
    MemoryLayout id = C_TYPES.get("int").withName("id");
    MemoryLayout score = C_TYPES.get("short").withName("score");

    List<MemoryLayout> members = new ArrayList<>();
    long offset = 0;
    offset = addField(members, offset, kind);
    offset = addField(members, offset, id);
    offset = addField(members, offset, score);

    long structAlignment = Math.max(
        kind.byteAlignment(),
        Math.max(id.byteAlignment(), score.byteAlignment())
    );
    long tailPadding = paddingFor(offset, structAlignment);
    if (tailPadding > 0) {
        members.add(MemoryLayout.paddingLayout(tailPadding));
    }

    return MemoryLayout.structLayout(members.toArray(MemoryLayout[]::new));
}
```

This helper avoids hardcoding the example's padding numbers. For structs with `_Alignas`, `#pragma pack`, `__attribute__((packed))`, or special ABI rules, adjust the alignment and calculation to match the exact compiler that built the native library.

## 5. Reading and Writing Fields by Offset

Once you have the right layout, `byteOffset(PathElement...)` computes a field's position via a layout path. For direct struct fields, use `PathElement.groupElement("field_name")`. For nested fields, chain multiple path elements; for array elements at a fixed index, add `PathElement.sequenceElement(index)`.

The following example allocates memory according to the layout and then reads and writes each field. Access types are retrieved from canonical layouts to preserve the exact size and alignment of the current ABI:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

import java.util.Map;

import static java.lang.foreign.MemoryLayout.PathElement.groupElement;

Map<String, MemoryLayout> c = Linker.nativeLinker().canonicalLayouts();
ValueLayout.OfByte C_CHAR = (ValueLayout.OfByte) c.get("char");
ValueLayout.OfInt C_INT = (ValueLayout.OfInt) c.get("int");
ValueLayout.OfShort C_SHORT = (ValueLayout.OfShort) c.get("short");

MemoryLayout recordLayout = recordLayout(); // layout created in the previous example

try (Arena arena = Arena.ofConfined()) {
    MemorySegment record = arena.allocate(recordLayout);

    long kindOffset = recordLayout.byteOffset(groupElement("kind"));
    long idOffset = recordLayout.byteOffset(groupElement("id"));
    long scoreOffset = recordLayout.byteOffset(groupElement("score"));

    record.set(C_CHAR, kindOffset, (byte) 'A');
    record.set(C_INT, idOffset, 42);
    record.set(C_SHORT, scoreOffset, (short) 900);

    byte kind = record.get(C_CHAR, kindOffset);
    int id = record.get(C_INT, idOffset);
    short score = record.get(C_SHORT, scoreOffset);
}
```

`Arena.allocate(recordLayout)` allocates memory with the size and alignment specified by the layout. `MemorySegment.get` and `set` operations still check memory bounds and the alignment of the access type. Consequently, an incorrectly computed offset or a layout that does not reflect the real native structure can cause access errors or corrupt data.

### Nested Fields and Arrays

A layout path can traverse multiple levels. For example, if `header` is a sub-struct and `items` is a sequence, you can compute the offset of a nested field as follows:

```java
long headerCodeOffset = OUTER_LAYOUT.byteOffset(
    groupElement("header"),
    groupElement("code")
);

long thirdItemValueOffset = OUTER_LAYOUT.byteOffset(
    groupElement("items"),
    MemoryLayout.PathElement.sequenceElement(2),
    groupElement("value")
);
```

The size of the element layout determines the stride between elements in the sequence. When a sequence contains structs, the struct size must include trailing padding; if tail padding is missing, offsets from the second element onward will be wrong.

## 6. Special Alignment and Packed Structs

Some C programs use alignment rules different from ordinary structs. For example, compilers may support `#pragma pack` or `__attribute__((packed))` to reduce padding. These are compiler/ABI-dependent directives; the Java layout must replicate the compiler's actual output.

`withByteAlignment(long)` creates a layout with a different alignment constraint. The alignment value must be a power of 2. For a packed struct using alignment 1 for an `int` field, the representation idea looks like:

```java
MemoryLayout packedInt = C_INT.withByteAlignment(1).withName("id");

MemoryLayout packedRecord = MemoryLayout.structLayout(
    C_CHAR.withName("kind"),
    packedInt
);
```

Then the `id` field can start immediately after `kind`, without padding for 4-byte alignment. Only use this approach if the native struct is genuinely compiled with the corresponding packed rules. Some native linkers may reject packed structs when the layout is used in a function descriptor; support depends on the linker and ABI.

For structures aligned larger than the natural alignment of their fields, you can set alignment on the group layout with `withByteAlignment(...)` and add trailing padding so the size meets ABI requirements. Do not guess alignment; verify it with the C compiler.

## 7. Verifying Layouts with the C Compiler

Before using a Java layout to exchange data with a native library, verify size, alignment, and offsets using the exact compiler and flags used to compile the library. In C11, you can use `sizeof`, `_Alignof`, and `offsetof`:

```c
#include <stddef.h>
#include <stdio.h>

struct Record {
    char kind;
    int id;
    short score;
};

int main(void) {
    printf("size=%zu\n", sizeof(struct Record));
    printf("alignment=%zu\n", _Alignof(struct Record));
    printf("kind=%zu\n", offsetof(struct Record, kind));
    printf("id=%zu\n", offsetof(struct Record, id));
    printf("score=%zu\n", offsetof(struct Record, score));
}
```

Compare these values against `recordLayout.byteSize()`, `recordLayout.byteAlignment()`, and the `byteOffset(...)` results in Java. If the library was compiled with flags like `-fpack-struct`, `#pragma pack`, or other ABI options, the verification program must use the exact same configuration.

## 8. Common Mistakes

- **Assuming `structLayout` inserts padding automatically:** components are placed consecutively; required padding must be declared explicitly.
- **Omitting trailing padding:** the struct size and the stride of struct arrays will no longer match `sizeof` on the C side.
- **Hardcoding offsets for all platforms:** C type sizes and alignments can change across ABIs. Obtain basic types from `canonicalLayouts()` and compute offsets from the layout.
- **Substituting Java types of the same name for C types:** C `long` does not always have the same size as Java `long`; `size_t` also depends on the data model.
- **Lowering alignment to avoid layout creation errors:** only do this when the native struct is genuinely packed or the ABI requires weaker alignment.
- **Treating padding bytes as data:** padding serves layout purposes, not meaningful fields. The values of these bytes may be uninitialized; do not use them as business data or wire format fields.
- **Ignoring byte order:** alignment and padding do not determine the byte order of integers. When reading binary formats or network protocols, follow the explicitly specified byte order rather than assuming it matches the native layout.

`structLayout` describes sequential fields of a C struct. For a C `union`, members share the same starting offset; use `MemoryLayout.unionLayout(...)` instead of `structLayout(...)`.

## Conclusion

To map a C struct accurately, first determine the ABI and the layout of each C type. Then compute the padding before each field, field offsets, struct alignment, and trailing padding; describe those components using `structLayout` and `paddingLayout`. Use `byteOffset` to access fields by name, use canonical layouts to adapt to the platform, and verify results using `sizeof`, `_Alignof`, and `offsetof` from the C compiler.

## References

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [MemoryLayout — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemoryLayout.html)
- [StructLayout — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/StructLayout.html)
- [PaddingLayout — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/PaddingLayout.html)
- [Linker — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Linker.html)
- [java.lang.foreign — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/package-summary.html)
